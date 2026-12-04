"""0.24.0 UI revamp, Phase 1, in a VISIBLE window, on the synthetic demo
(embryo_tissue_demo.zarr) only.

Usage: python ui_revamp_0_24_gui_test.py OUT_DIR   (a scratch folder: its outputs are replaced)
Tests the folder in VC_TOOL (default: the tool folder this script is in).
Checks (the user's UI feedback of 2026-12-03, items 4, 7, 8, 9 and 11):
- the panel has no "Read x MB in x s" line, no "J over a 2D view..." line
  and no "Open last crop in a new window" button;
- a region's editable rectangle lies on its solid line (the region as
  cropped), in all three 2D views; Select shows its frame there;
- real key presses on the XY view: R, P, S still pick their tools; E, L,
  Shift+L, T, 7, F, B, Ctrl+C, Ctrl+V do nothing;
- the status bar (the user's wish): with the REAL mouse pointer moved
  (it goes back afterwards; leave the mouse alone) over XY, XZ and
  YZ, the position there on the left and the tool's keys on the right,
  both at once; the keys take at most half the bar; napari's own key
  list is empty;
- Max projection waits for a depth ("choose depth..."); a depth starts
  it; No projection goes back to "choose depth...";
- after a crop, the status names the crop without "checked", and the
  crop passed its check (last_results).
Saves select_frame.png (Select on the region), status_bar_xz.png,
projection_waiting.png and crop_done.png. The script answers every dialog itself.
"""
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
from qtpy.QtCore import QPoint, Qt  # noqa: E402
from qtpy.QtGui import QCursor  # noqa: E402
from qtpy.QtTest import QTest  # noqa: E402
from qtpy.QtWidgets import QApplication  # noqa: E402

from volume_cropper import crop_gui  # noqa: E402
from volume_cropper import load_dialog  # noqa: E402
from volume_cropper import ortho_views as ov  # noqa: E402

DEMO = TOOL.parent / "volume_cropper_demo_data" / "embryo_tissue_demo.zarr"
shutil.rmtree(OUT / "crops", ignore_errors=True)
results, messages, told = [], [], []


def pump(s):
    end = time.time() + s
    while time.time() < end:
        QApplication.instance().processEvents()
        time.sleep(0.02)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}", flush=True)


crop_gui.QMessageBox.warning = staticmethod(
    lambda *a, **k: messages.append(a[1:3]))
crop_gui.QMessageBox.critical = staticmethod(
    lambda *a, **k: messages.append(a[1:3]))
crop_gui.QMessageBox.information = staticmethod(
    lambda *a, **k: told.append(a[1:3]))
crop_gui._confirm = lambda *a: True
load_dialog.LoadDialog.exec = lambda self: 1     # "What to load": accepted

viewer, w = crop_gui.open_window(show=True)
viewer.window._qt_window.resize(1600, 1000)
# Always on top for this check: Windows does not let a program started in
# the background bring its window to the front, and in section 3b the real
# mouse pointer must reach the views. (Changing the flag hides the window,
# hence show() again.)
viewer.window._qt_window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,
                                       True)
viewer.window._qt_window.show()
w._may_discard_boxes = lambda action: True
pump(2)
w.open_image(DEMO)
pump(5)
w.output_folder = str(OUT / "crops")
ortho = w.ortho

# --- 1. Lines and buttons removed (items 4a, 4b, 11) ---------------------------------
check("no Read line, no J line, no Open last crop button",
      not hasattr(w, "read_info") and not hasattr(w, "open_last_button")
      and not hasattr(w, "_open_last_crop"))

# --- 2. The editable rectangle lies on the solid line (item 8) ---------------------------
extent = {a: w.image.extent(a) for a in "zyx"}
size = {a: hi - lo for a, (lo, hi) in extent.items()}
# a region with edges between voxels, so that rounding outward shows
ranges = {a: (extent[a][0] + 0.31 * size[a] + 0.37,
              extent[a][0] + 0.62 * size[a] + 0.41) for a in "zyx"}
i = w._new_box(ranges)
w._refresh(select=i)
pump(2)
on_line = True
for name, view in ortho.views.items():
    if name not in ov.VIEWS_2D:
        continue
    k = view.shape_boxes.index(i)
    corners = np.asarray(view.shapes.data[k], dtype=float)[:, -2:]
    on_line &= bool(np.allclose(
        corners, ov.rectangle(ortho.box_ranges[i], view.plane)))
check("the editable rectangle is the region as cropped, in XY, XZ, YZ",
      on_line)
w.ortho.set_tool("select")
xy = ortho.views["XY"]
xy.shapes.selected_data = {xy.shape_boxes.index(i)}
pump(1)
viewer.screenshot(str(OUT / "select_frame.png"), canvas_only=False)

# --- 3. Real key presses on the XY view (item 9) ------------------------------------
canvas = viewer.window._qt_viewer.canvas.native
viewer.layers.selection.active = xy.shapes
canvas.setFocus()
pump(0.5)


def key(k, mod=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(canvas, k, mod)
    pump(0.3)


key(Qt.Key.Key_R)
check("R picks the rectangle tool", xy.shapes.mode == "add_rectangle",
      xy.shapes.mode)
key(Qt.Key.Key_S)
check("S picks Select", xy.shapes.mode == "select", xy.shapes.mode)
regions = len(w.boxes)
xy.shapes.selected_data = {xy.shape_boxes.index(i)}
shift = Qt.KeyboardModifier.ShiftModifier
ctrl = Qt.KeyboardModifier.ControlModifier
for k, mod, label in ((Qt.Key.Key_E, None, "E"), (Qt.Key.Key_L, None, "L"),
                      (Qt.Key.Key_L, shift, "Shift+L"),
                      (Qt.Key.Key_T, None, "T"), (Qt.Key.Key_7, None, "7"),
                      (Qt.Key.Key_F, None, "F"), (Qt.Key.Key_B, None, "B"),
                      (Qt.Key.Key_C, ctrl, "Ctrl+C"),
                      (Qt.Key.Key_V, ctrl, "Ctrl+V")):
    key(k, mod if mod is not None else Qt.KeyboardModifier.NoModifier)
    check(f"{label} does nothing", xy.shapes.mode == "select"
          and len(w.boxes) == regions, xy.shapes.mode)
key(Qt.Key.Key_P)
check("P picks the polygon tool", xy.shapes.mode == "add_polygon",
      xy.shapes.mode)
w.ortho.set_tool("pan_zoom")
pump(0.5)

# --- 3b. The status bar: position on the left, keys on the right, in every view -------
coords = viewer.window._status_bar._coordinates     # napari's position label
keys_label = ortho.keys_label
# The REAL mouse pointer is moved (QCursor.setPos), so that Windows sends
# the events a hand on the mouse makes. (QTest.mouseMove never reached the
# canvas as a mouse move: the status stayed "Ready"; napari's own tests
# feed vispy events instead.) The pointer goes back where it was after.
window = viewer.window._qt_window
window.raise_()
window.activateWindow()
pump(0.5)
pointer_before = QCursor.pos()
for name in ("XY", "XZ", "YZ"):
    native = ortho._qt_viewers[name].canvas.native
    for fx in (0.45, 0.55):            # two moves: an Enter, then a Move
        QCursor.setPos(native.mapToGlobal(QPoint(
            int(native.width() * fx), int(native.height() * 0.5))))
        pump(0.6)
    under = QApplication.widgetAt(QCursor.pos())
    if under is not native and not native.isAncestorOf(under):
        check(f"mouse over {name}: the window is on top (another window "
              "covers it: move it away and run again)", False,
              type(under).__name__)
        continue
    status = viewer.status
    text = status.get("coordinates", "") if isinstance(status, dict) else ""
    check(f"mouse over {name}: position on the left, keys on the right",
          any(ch.isdigit() for ch in text) and coords.isVisible()
          and keys_label.isVisible() and keys_label.text() == ov.TOOL_HELP,
          f"{text.strip()[:60]!r}, keys shown {keys_label.isVisible()}")
    if name == "XZ":
        viewer.screenshot(str(OUT / "status_bar_xz.png"), canvas_only=False)
QCursor.setPos(pointer_before)
bar = viewer.window._qt_window.statusBar()
check("the keys take at most half the status bar",
      keys_label.width() <= bar.width() // 2 + 1,
      f"{keys_label.width()} of {bar.width()} px")
check("napari's own key list is empty", viewer.help == "", repr(viewer.help))

# --- 4. Projection waits for a depth (item 7) -------------------------------------
mode, depth = w.projection_combo, w.through_combo


def choose(combo, data):
    combo.setCurrentIndex(combo.findData(data))
    w._on_projection()
    pump(3)


choose(mode, "max")
check("Max alone projects nothing yet", ortho.projection == "none"
      and depth.currentIndex() == 0 and depth.isEnabled(),
      f"{ortho.projection}, {depth.currentText()!r}")
viewer.screenshot(str(OUT / "projection_waiting.png"), canvas_only=False)
choose(depth, "full")
check("a depth starts it", ortho.projection == "max", ortho.projection)
choose(mode, "none")
check("No projection: back to slices and \"choose depth...\"",
      ortho.projection == "none" and depth.currentIndex() == 0
      and not depth.isEnabled())

# --- 5. The status after a crop (item 4f) ------------------------------------------
w._refresh(select=i)
w.crop("zarr")
end = time.time() + 300
pump(0.5)
while w._busy and time.time() < end:
    pump(0.2)
pump(0.5)
status = w.status.text()
check("crop done, the status does not say what was checked",
      status.startswith("Done.") and "checked" not in status.lower()
      and "CHECK FAILED" not in status, status.replace("\n", " | ")[:160])
check("the crop passed its check", bool(w.last_results)
      and not any(r.problems for r in w.last_results)
      and w.last_results[-1].path.exists() and not messages, str(messages))
viewer.screenshot(str(OUT / "crop_done.png"), canvas_only=False)

print(f"\n{sum(results)} of {len(results)} checks passed.")
if messages:
    print("messages:", messages)
pump(1)
QApplication.instance().closeAllWindows()
pump(1)
