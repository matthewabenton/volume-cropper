"""0.24.0 UI revamp, Phases 2b, 3 and 4, in a VISIBLE window, on the
synthetic demo (embryo_tissue_demo.zarr) and a small synthetic TIFF only.

Usage: python ui_revamp_0_24_phase34_gui_test.py OUT_DIR   (a scratch folder: its outputs are replaced)
Tests the folder in VC_TOOL (default: the tool folder this script is in).
Checks (the user's UI feedback of 2026-12-03 and UI_REVAMP_PLAN.md):
- Phase 2b, with the REAL mouse: over the selected region's right edge in
  XY the pointer is a left-right arrow; dragging that edge moves only the
  region's x end; dragging the top left corner moves its y and x starts;
  dragging the centre diamond in XZ moves the region in z and x without
  changing its size;
- Phase 3: the XZ/YZ resolution list (Like XY at first, then Auto, then
  levels with their voxel sizes, z x y x x); zooming XY out makes napari
  show a coarser level in XY, and with Like XY the XZ and YZ views follow
  it (one level only); with Auto they read every level again;
- Phase 4: the Output part has "Crop and save as OME-Zarr..." and "Crop
  and save as TIFF..." and no folder or ticks; Save regions is next to
  Load regions; each button opens its window (clicked for real, answered
  by the script): the OME-Zarr window starts with the selected region
  ticked, all channels, Overwrite unticked; a crop of channels 0 and 2 is
  written and checked; the TIFF window starts in that folder, lists the
  levels with their voxel sizes and the whole image (unticked when there
  are regions); a region and the whole image at level 2, compressed, are
  written; a second OME-Zarr crop without Overwrite is refused with a
  message over the window, which stays open; Settings has the Crop
  windows tab; for a TIFF file the OME-Zarr button is greyed out.
The REAL mouse pointer is moved and its left button pressed on the views
(it goes back afterwards; leave the mouse alone while it runs). Saves
edges_2d.png, side_like_xy.png, output_part.png, zarr_window.png,
tiff_window.png, settings_crop_windows.png. Own settings file in OUT_DIR.
"""
import ctypes
import faulthandler
import os
import shutil
import sys
import time
from pathlib import Path

faulthandler.enable()
TOOL = Path(os.environ.get(
    "VC_TOOL", str(Path(__file__).resolve().parents[1])))
sys.path.insert(0, str(TOOL))
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
# A settings file of its own (fresh each run), so that the check never
# reads or changes the user's own settings; set before the tool is imported.
(OUT / "settings.json").unlink(missing_ok=True)
os.environ["VOLUME_CROPPER_SETTINGS"] = str(OUT / "settings.json")
import numpy as np  # noqa: E402
import tifffile  # noqa: E402
from qtpy.QtCore import QPoint, Qt, QTimer  # noqa: E402
from qtpy.QtGui import QCursor  # noqa: E402
from qtpy.QtWidgets import QApplication  # noqa: E402

from volume_cropper import core as vc  # noqa: E402
from volume_cropper import crop_gui  # noqa: E402
from volume_cropper import file_images as fi  # noqa: E402
from volume_cropper import load_dialog  # noqa: E402
from volume_cropper import ortho_views as ov  # noqa: E402
from volume_cropper.crop_window import WHOLE, CropWindow  # noqa: E402

DEMO = TOOL.parent / "volume_cropper_demo_data" / "embryo_tissue_demo.zarr"
CROPS = OUT / "crops"
shutil.rmtree(CROPS, ignore_errors=True)
results, messages = [], []

# The real left mouse button (Windows): pressed and released where the
# pointer is.
_USER32 = ctypes.windll.user32
_LEFT_DOWN, _LEFT_UP = 0x0002, 0x0004


def pump(s):
    end = time.time() + s
    while time.time() < end:
        QApplication.instance().processEvents()
        time.sleep(0.02)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}", flush=True)


def canvas_of(name):
    return w.ortho._qt_viewers[name].canvas.native


def on_canvas(name, v, h) -> QPoint:
    """A point (µm) of a 2D view, in its canvas' pixels."""
    canvas = canvas_of(name)
    cam = ov.camera(w.ortho.views[name].model)
    cv, ch = list(cam.center)[-2:]
    return QPoint(int(round((h - ch) * cam.zoom + canvas.width() / 2)),
                  int(round((v - cv) * cam.zoom + canvas.height() / 2)))


def hover(name, point, settle=0.6) -> bool:
    """Move the REAL pointer to a canvas point; whether the canvas is what
    lies under it (else nothing may be pressed there)."""
    canvas = canvas_of(name)
    QCursor.setPos(canvas.mapToGlobal(point))
    pump(settle)
    under = QApplication.widgetAt(QCursor.pos())
    return under is canvas or (under is not None
                               and canvas.isAncestorOf(under))


def real_drag(name, start: QPoint, dx: int, dy: int, steps=15) -> bool:
    """Press the REAL left button at start (canvas pixels), move by dx, dy
    in steps, release. Only if the canvas is under the pointer."""
    if not hover(name, start, 0.4):
        return False
    canvas = canvas_of(name)
    _USER32.mouse_event(_LEFT_DOWN, 0, 0, 0, 0)
    pump(0.2)
    for k in range(1, steps + 1):
        QCursor.setPos(canvas.mapToGlobal(QPoint(start.x() + dx * k // steps,
                                                 start.y() + dy * k // steps)))
        pump(0.05)
    pump(0.2)
    _USER32.mouse_event(_LEFT_UP, 0, 0, 0, 0)
    pump(1.0)
    return True


def when_modal(handler, tries=60):
    """Call handler(dialog) once a modal crop window is open (the button's
    exec waits for it to close). If the handler leaves it open, Close."""
    def attempt(left):
        dialog = QApplication.activeModalWidget()
        if not isinstance(dialog, CropWindow):
            if left:
                QTimer.singleShot(250, lambda: attempt(left - 1))
            else:
                check("a crop window opened", False)
            return
        try:
            handler(dialog)
        except Exception as err:                    # noqa: BLE001
            check(f"crop window handler ran ({err!r})", False)
        finally:
            try:
                if dialog.isVisible():
                    dialog.reject()
            except RuntimeError:                    # (deleted after Crop)
                pass
    QTimer.singleShot(500, lambda: attempt(tries))


def wait_for_crop(seconds=180):
    end = time.time() + seconds
    pump(0.5)
    while time.time() < end and w._busy:
        pump(0.2)
    pump(0.5)
    return not w._busy


def checked_ok():
    return bool(w.last_results) and not any(r.problems
                                            for r in w.last_results)


crop_gui.QMessageBox.warning = staticmethod(
    lambda *a, **k: messages.append(a[:3]))
crop_gui.QMessageBox.critical = staticmethod(
    lambda *a, **k: messages.append(a[:3]))
crop_gui._confirm = lambda *a: True
load_dialog.LoadDialog.exec = lambda self: 1     # "What to load": accepted

viewer, w = crop_gui.open_window(show=True)
window = viewer.window._qt_window
area = QApplication.primaryScreen().availableGeometry()
window.resize(min(1600, area.width() - 40), min(1000, area.height() - 80))
window.move(area.topLeft())
# Always on top for this check: Windows does not let a program started in
# the background bring its window to the front, and the real pointer must
# reach the views. (Changing the flag hides the window, hence show().)
window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
window.show()
w._may_discard_boxes = lambda action: True
pump(2)
w.open_image(DEMO)
pump(5)
ortho = w.ortho
pointer_before = QCursor.pos()

# --- Phase 2b: edges, corners and the centre in 2D (real mouse) ------------------------
i = w._new_box({"z": (200.0, 500.0), "y": (300.0, 600.0),
                "x": (300.0, 600.0)})
w._refresh(select=i)
w.ortho.set_tool("pan_zoom")
pump(1.5)
# The checks use the panel's values (the region as the user set it). The
# drawn region (ortho.box_ranges) is the region as cropped: rounded out
# to the coarsest kept level's voxels, so a moved start can shift the
# drawn end by a few µm (Phase 1, item 8); it must hold the panel's.


def panel_ranges():
    return {a: tuple(w.boxes[i].ranges[a]) for a in "zyx"}


def size(r, a):
    return r[a][1] - r[a][0]


def near(a, b, pixels, zoom):
    """Within 2 pixels and one finest voxel (4 µm) of the expected move."""
    return abs(a - b) < 4.0 + 2 / zoom


def drawn_holds_panel():
    drawn = ortho.box_ranges[i]
    return all(drawn[a][0] <= lo + 1e-6 and drawn[a][1] >= hi - 1e-6
               for a, (lo, hi) in panel_ranges().items())


before, drawn = panel_ranges(), dict(ortho.box_ranges[i])
xy_zoom = ortho._zoom(ortho.views["XY"])
edge = on_canvas("XY", sum(drawn["y"]) / 2, drawn["x"][1])
hover("XY", edge)
check("XY: over the right edge the pointer is a left-right arrow",
      canvas_of("XY").cursor().shape() == Qt.CursorShape.SizeHorCursor,
      str(canvas_of("XY").cursor().shape()))
done = real_drag("XY", edge, 40, 0)
after = panel_ranges()
moved = after["x"][1] - before["x"][1]
check("XY: dragging the right edge 40 px moves only x's end",
      done and near(moved, 40 / xy_zoom, 2, xy_zoom)
      and after["x"][0] == before["x"][0] and after["y"] == before["y"]
      and after["z"] == before["z"],
      f"x {before['x']} -> {after['x']} ({moved:.1f} um, expected "
      f"{40 / xy_zoom:.1f}); y {after['y']}, z {after['z']}")
before, drawn = panel_ranges(), dict(ortho.box_ranges[i])
corner = on_canvas("XY", drawn["y"][0], drawn["x"][0])
done = real_drag("XY", corner, -30, -30)
after = panel_ranges()
check("XY: dragging the top left corner moves the y and x starts only",
      done and near(before["y"][0] - after["y"][0], 30 / xy_zoom, 2, xy_zoom)
      and near(before["x"][0] - after["x"][0], 30 / xy_zoom, 2, xy_zoom)
      and after["y"][1] == before["y"][1]
      and after["x"][1] == before["x"][1] and after["z"] == before["z"],
      f"y {before['y']} -> {after['y']}, x {before['x']} -> {after['x']} "
      f"(expected {30 / xy_zoom:.1f} um)")
before, drawn = panel_ranges(), dict(ortho.box_ranges[i])
xz = ortho.views["XZ"]
xz_zoom = ortho._zoom(xz)
v_axis, h_axis = xz.plane
centre = on_canvas("XZ", sum(drawn[v_axis]) / 2, sum(drawn[h_axis]) / 2)
hover("XZ", centre)
check("XZ: over the centre diamond the pointer is a cross of arrows",
      canvas_of("XZ").cursor().shape() == Qt.CursorShape.SizeAllCursor,
      str(canvas_of("XZ").cursor().shape()))
done = real_drag("XZ", centre, 25, 20)
after = panel_ranges()
check("XZ: dragging the centre moves the region in z and x, same size",
      done
      and near(after[v_axis][0] - before[v_axis][0], 20 / xz_zoom, 2, xz_zoom)
      and near(after[h_axis][0] - before[h_axis][0], 25 / xz_zoom, 2, xz_zoom)
      and all(abs(size(after, a) - size(before, a)) < 1e-6 for a in "zx")
      and after["y"] == before["y"],
      f"{v_axis} {before[v_axis]} -> {after[v_axis]}, {h_axis} "
      f"{before[h_axis]} -> {after[h_axis]} (expected {20 / xz_zoom:.1f}, "
      f"{25 / xz_zoom:.1f} um)")
check("the drawn region holds the panel's (rounded out, as cropped)",
      drawn_holds_panel(), f"{panel_ranges()} in {ortho.box_ranges[i]}")
viewer.screenshot(str(OUT / "edges_2d.png"), canvas_only=False)

# --- Phase 3: the XZ/YZ resolution list -------------------------------------------------
texts = [w.side_combo.itemText(k) for k in range(w.side_combo.count())]
check("XZ/YZ list: Like XY (chosen), Auto, then the levels with z x y x x",
      w.side_combo.currentIndex() == 0 and texts[0].startswith("Like XY")
      and texts[1].startswith("Auto") and len(texts) == 2 + 4
      and texts[2].count("×") == 2, " | ".join(texts))
start_level = ortho._levels_shown.get("XY")
cam = ov.camera(ortho.views["XY"].model)
cam.zoom = cam.zoom / 6                         # zoom out: a coarser level
end = time.time() + 15
while time.time() < end and ortho._levels_shown.get("XY") == start_level:
    pump(0.3)
pump(2)
xy_level = ortho._levels_shown.get("XY")
side_levels = {name: tuple(ortho.views[name].channel_layers[0].vc_levels)
               for name in ("XZ", "YZ")}
check("zoomed out: XY shows a coarser level",
      xy_level is not None and start_level is not None
      and xy_level > start_level, f"{start_level} -> {xy_level}")
check("Like XY: XZ and YZ show that level only",
      all(levels == (xy_level,) for levels in side_levels.values())
      and all(ortho._levels_shown.get(n) == xy_level for n in ("XZ", "YZ")),
      f"{side_levels}, shown {ortho._levels_shown}")
check("the list says which level",
      w.side_combo.itemText(0) == f"Like XY (level {xy_level})",
      w.side_combo.itemText(0))
viewer.screenshot(str(OUT / "side_like_xy.png"), canvas_only=False)
w.side_combo.setCurrentIndex(1)
w.side_combo.activated.emit(1)
pump(3)
n = len(w.image.levels)
check("Auto: XZ and YZ read every level again",
      all(tuple(ortho.views[name].channel_layers[0].vc_levels)
          == tuple(range(n)) for name in ("XZ", "YZ")),
      w.side_combo.itemText(1))
w.side_combo.setCurrentIndex(0)
w.side_combo.activated.emit(0)
pump(2)
cam.zoom = cam.zoom * 6
pump(2)

# --- Phase 4: the Output part and the crop windows --------------------------------------
buttons = {b.text(): b for b in w.findChildren(crop_gui.QPushButton)}
output = w.sections["output"].body
check("Output part: the two crop buttons, no folder field or ticks",
      output.isAncestorOf(w.zarr_button) and output.isAncestorOf(w.tiff_button)
      and w.zarr_button.isEnabled() and w.tiff_button.isEnabled()
      and not output.findChildren(crop_gui.QCheckBox)
      and not output.findChildren(crop_gui.QLineEdit))
save, load = buttons.get("Save regions…"), buttons.get("Load regions…")
check("Save regions is next to Load regions",
      save is not None and load is not None
      and save.parentWidget() is load.parentWidget()
      and abs(save.y() - load.y()) < 5 and not output.isAncestorOf(save))
w.sections["output"].grab().save(str(OUT / "output_part.png"))

j = w._new_box({"z": (100.0, 300.0), "y": (100.0, 250.0),
                "x": (650.0, 850.0)})
w._refresh(select=i)                            # the first one selected
pump(1)
seen = {}


def zarr_window(dialog):
    seen["zarr title"] = dialog.windowTitle()
    seen["zarr ticked"] = dialog.ticked()
    seen["zarr rows"] = dialog.region_list.count()
    seen["zarr channels"] = [c.isChecked() for c in dialog.channel_checks]
    seen["zarr overwrite"] = dialog.overwrite_check.isChecked()
    seen["zarr folder"] = dialog.folder_edit.text()
    dialog.folder_edit.setText(str(CROPS))
    dialog.channel_checks[1].setChecked(False)
    pump(0.5)
    seen["zarr total"] = dialog.total_label.text()
    dialog.grab().save(str(OUT / "zarr_window.png"))
    dialog.crop_button.click()


when_modal(zarr_window)
w.zarr_button.click()                           # waits until it closes
check("OME-Zarr window: title, both regions listed, the selected ticked",
      seen.get("zarr title") == "Crop and save as OME-Zarr"
      and seen.get("zarr rows") == 2 and seen.get("zarr ticked") == [i],
      str({k: v for k, v in seen.items() if k.startswith("zarr")}))
check("... all channels ticked, Overwrite not, no folder yet (Settings)",
      seen.get("zarr channels") == [True] * 3
      and seen.get("zarr overwrite") is False
      and seen.get("zarr folder") == "")
check("... the total for 1 crop", str(seen.get("zarr total", "")).startswith(
    "1 crop, "), seen.get("zarr total"))
ok = wait_for_crop()
zarr_out = vc.output_path_for(w.image, w.boxes[i], CROPS)
shape = (vc.open_image(zarr_out).levels[0].array.shape
         if zarr_out.exists() else None)
check("the crop: channels 0 and 2 only, checked OK",
      ok and checked_ok() and shape is not None and shape[0] == 2,
      f"{zarr_out.name} {shape}; {w.status.text()[:120]}")


def tiff_window(dialog):
    seen["tiff folder"] = dialog.folder_edit.text()
    seen["tiff levels"] = [dialog.level_combo.itemText(k)
                           for k in range(dialog.level_combo.count())]
    rows = [dialog.items[r].index for r in range(dialog.region_list.count())]
    seen["tiff rows"] = rows
    seen["tiff ticked"] = dialog.ticked()
    seen["tiff compress"] = dialog.compress_check.isChecked()
    dialog.level_combo.setCurrentIndex(dialog.level_combo.findData(2))
    dialog.region_list.item(rows.index(WHOLE)).setCheckState(
        Qt.CheckState.Checked)
    dialog.compress_check.setChecked(True)
    pump(0.5)
    seen["tiff total"] = dialog.total_label.text()
    dialog.grab().save(str(OUT / "tiff_window.png"))
    dialog.crop_button.click()


when_modal(tiff_window)
w.tiff_button.click()
levels = seen.get("tiff levels", [])
check("TIFF window: starts in the folder used last",
      seen.get("tiff folder") == str(CROPS), seen.get("tiff folder"))
check("... its levels with their voxel sizes",
      len(levels) == 4 and levels[0].startswith("full resolution: ")
      and levels[2].startswith("level 2: ") and levels[2].count("×") == 2,
      " | ".join(levels))
check("... the whole image listed first, unticked (there are regions)",
      seen.get("tiff rows", [None])[0] == WHOLE
      and WHOLE not in seen.get("tiff ticked", [WHOLE])
      and seen.get("tiff compress") is False,
      f"{seen.get('tiff rows')} ticked {seen.get('tiff ticked')}")
check("... the total for 2 TIFFs", str(seen.get("tiff total", "")).startswith(
    "2 TIFFs, "), seen.get("tiff total"))
ok = wait_for_crop()
names = sorted(p.name for p in CROPS.glob("*.tif"))
region_tif = vc.tiff_path_for(vc.output_path_for(w.image, w.boxes[i], CROPS),
                              2).name
whole_tif = "embryo_tissue_demo_whole_image_level2.tif"
compressed, whole_shape = False, None
if (CROPS / whole_tif).exists():
    with tifffile.TiffFile(CROPS / whole_tif) as tif:
        compressed = tif.pages.first.compression.name == "ZSTD"
        whole_shape = tif.series[0].shape
check("the TIFFs: the region and the whole image at level 2, zstd, checked",
      ok and checked_ok() and names == sorted([region_tif, whole_tif])
      and compressed and whole_shape is not None
      and whole_shape[0] == 100 and whole_shape[-1] == 125,
      f"{names}; whole {whole_shape}; {w.status.text()[:120]}")


def zarr_again(dialog):
    messages.clear()
    dialog.crop_button.click()                  # Overwrite unticked
    pump(0.5)
    seen["again"] = (list(messages), dialog.isVisible(), dialog)


when_modal(zarr_again)
w.zarr_button.click()
told, still_open, dialog = seen.get("again", ([], False, None))
check("existing crop without Overwrite: refused over the window, which "
      "stayed open",
      told and told[-1][0] is dialog and told[-1][1] == "Output exists"
      and zarr_out.name in told[-1][2] and still_open and not w._busy,
      str([t[1:] for t in told]))
messages.clear()                                # (that one was expected)
seen.clear()


def settings_exec(dialog):
    seen["tabs"] = [dialog.tabs.tabText(k) for k in range(dialog.tabs.count())]
    dialog.tabs.setCurrentIndex(3)
    dialog.show()
    pump(0.8)
    seen["crop widgets"] = sorted(dialog.crop_widgets)
    dialog.grab().save(str(OUT / "settings_crop_windows.png"))
    dialog.hide()
    return 0


crop_gui.SettingsDialog.exec = settings_exec
w._open_settings()
pump(0.5)
check("Settings: the Crop windows tab (folder, TIFF resolution)",
      seen.get("tabs") == ["Window", "View", "Autocropper", "Crop windows"]
      and seen.get("crop widgets") == ["folder", "tiff_level", "tiff_voxel"],
      str(seen))

stack = OUT / "stack.tif"
tifffile.imwrite(stack, np.zeros((4, 32, 32), np.uint16),
                 photometric="minisblack")
w.open_image(stack, file_choice=fi.FileChoice())
pump(3)
check("a TIFF file: Crop and save as OME-Zarr greyed out, TIFF on",
      not w.zarr_button.isEnabled() and w.tiff_button.isEnabled()
      and w.zarr_button.toolTip().startswith("Only for an OME-Zarr"),
      w.zarr_button.toolTip())

QCursor.setPos(pointer_before)
check("no other messages", not messages, str([m[1:] for m in messages]))
print(f"{sum(results)}/{len(results)} checks passed", flush=True)
viewer.close()
pump(0.5)
sys.exit(0 if all(results) else 1)
