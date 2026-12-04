"""0.24.0 UI revamp, Phase 2, in a VISIBLE window, on the synthetic demo
(embryo_tissue_demo.zarr) only.

Usage: python ui_revamp_0_24_phase2_gui_test.py OUT_DIR   (a scratch folder: its outputs are replaced)
Tests the folder in VC_TOOL (default: the tool folder this script is in).
Checks (the user's UI feedback of 2026-12-03, items 4c-e, 5, 6, 10, 12 and
the status bar decisions; UI_REVAMP_PLAN.md Phase 2):
- the View part has no memory cache, Link zoom/pan or napari panels
  controls; the panel has no plan text below Ranges and no 3D-dot help;
- Settings opens with the tabs Window, View, Autocropper, Crop windows; its
  Window tab has the memory cache (with what is used now), Link zoom/pan,
  napari's layer panels and "Show the Ranges part"; the Ranges part is
  hidden at first and shown after ticking that and OK;
- Levels: no text lines below the histogram; with the REAL mouse pointer
  near the upper limit line, a tooltip "upper limit ...: drag to change";
- the status bar (the user's choices): with the REAL pointer over XY, XZ
  and YZ, all three positions with the unit once, each channel's value,
  and "(level N)" exactly when the view shows a level other than 0;
- the 3D view (switched on) has the short tip about its dots;
- no tooltip of the panel is longer than 2 sentences or 200 characters
  (as tests/test_tooltips.py, here on the demo).
The real mouse pointer is moved (it goes back afterwards; leave the mouse
alone while it runs). Saves settings_window_tab.png, ranges_shown.png,
levels_tooltip.png (a screen grab: tooltips are windows of their own),
status_bar_xy.png and status_bar_xz.png. The script answers every dialog
itself.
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
sys.path.insert(0, str(TOOL / "tests"))      # the tooltip rules
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
# A settings file of its own (fresh each run), so that the check never
# reads or changes the user's own settings; set before the tool is imported.
(OUT / "settings.json").unlink(missing_ok=True)
os.environ["VOLUME_CROPPER_SETTINGS"] = str(OUT / "settings.json")
from qtpy.QtCore import QPoint, Qt  # noqa: E402
from qtpy.QtGui import QCursor  # noqa: E402
from qtpy.QtWidgets import QApplication, QToolTip, QWidget  # noqa: E402

from volume_cropper import crop_gui  # noqa: E402
from volume_cropper import load_dialog  # noqa: E402
from volume_cropper import ortho_views as ov  # noqa: E402
from test_tooltips import (MAX_CHARACTERS, MAX_SENTENCES,  # noqa: E402
                           sentences)

DEMO = TOOL.parent / "volume_cropper_demo_data" / "embryo_tissue_demo.zarr"
shutil.rmtree(OUT / "crops", ignore_errors=True)
results, messages = [], []


def pump(s):
    end = time.time() + s
    while time.time() < end:
        QApplication.instance().processEvents()
        time.sleep(0.02)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}", flush=True)


def point_at(widget, fx, fy, settle=0.6):
    """Move the REAL pointer to a place in a widget (fractions of its
    size); returns whether the widget is what lies under it."""
    QCursor.setPos(widget.mapToGlobal(QPoint(int(widget.width() * fx),
                                             int(widget.height() * fy))))
    pump(settle)
    under = QApplication.widgetAt(QCursor.pos())
    return under is widget or (under is not None
                               and widget.isAncestorOf(under))


def screen_grab(widget, path, margin=60):
    """A grab of the screen around a widget (tooltips are windows of their
    own, so the widget's own grab would not show them)."""
    top_left = widget.mapToGlobal(QPoint(0, 0))
    screen = QApplication.screenAt(top_left) or QApplication.primaryScreen()
    origin = screen.geometry().topLeft()
    screen.grabWindow(0, top_left.x() - origin.x() - margin,
                      top_left.y() - origin.y() - margin,
                      widget.width() + 2 * margin,
                      widget.height() + 2 * margin).save(str(path))


crop_gui.QMessageBox.warning = staticmethod(
    lambda *a, **k: messages.append(a[1:3]))
crop_gui.QMessageBox.critical = staticmethod(
    lambda *a, **k: messages.append(a[1:3]))
crop_gui._confirm = lambda *a: True
load_dialog.LoadDialog.exec = lambda self: 1     # "What to load": accepted

viewer, w = crop_gui.open_window(show=True)
window = viewer.window._qt_window
# On the screen as a whole, at its top left: the pointer must reach the
# Levels histogram at the panel's bottom (with Windows' display scaling,
# 1600 x 1000 at the default place hung below the screen's edge)
area = QApplication.primaryScreen().availableGeometry()
window.resize(min(1600, area.width() - 40), min(1000, area.height() - 80))
window.move(area.topLeft())
# Always on top for this check: Windows does not let a program started in
# the background bring its window to the front, and the real mouse pointer
# must reach the views. (Changing the flag hides the window, hence show()
# again.)
window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
window.show()
w._may_discard_boxes = lambda action: True
pump(2)
w.open_image(DEMO)
pump(5)
ortho = w.ortho
pointer_before = QCursor.pos()

# --- 1. Lines and controls moved or removed (items 4c-e, 5) ------------------------------
check("View part: no cache, Link zoom/pan or napari panels controls",
      not any(hasattr(w, name) for name in
              ("cache_spin", "link_check", "napari_panels_check")))
check("no plan text below Ranges, no 3D-dot help below the regions",
      not hasattr(w, "plan_label") and not hasattr(w, "help_label"))
check("Levels: no text lines below the histogram",
      not hasattr(w.levels, "readout") and not hasattr(w.levels, "stats"))
check("the Ranges part is hidden at first", w.sections["ranges"].isHidden())

# --- 2. Settings in tabs; Window tab applies at OK (items 5, 6, 10) ------------------------
seen = {}


def settings_exec(dialog):
    """Stands in for the dialog's exec: shows it, looks at it, ticks
    "Show the Ranges part" and answers OK."""
    dialog.show()
    pump(2.5)              # (the cache line is filled by a timer)
    seen["tabs"] = [dialog.tabs.tabText(k) for k in range(dialog.tabs.count())]
    seen["window tab"] = dialog.tabs.currentIndex() == 0
    seen["checks"] = set(dialog.checks)
    seen["cache"] = dialog.cache_info.text()
    dialog.grab().save(str(OUT / "settings_window_tab.png"))
    dialog.checks["show_ranges"].setChecked(True)
    dialog.hide()
    return 1


crop_gui.SettingsDialog.exec = settings_exec
w._open_settings()
pump(1)
check("Settings has the tabs Window, View, Autocropper, Crop windows",
      seen.get("tabs") == ["Window", "View", "Autocropper", "Crop windows"]
      and seen.get("window tab"), str(seen.get("tabs")))
check("its Window tab has Link zoom/pan, napari's panels, Show Ranges",
      {"link_views", "napari_layer_panels", "show_ranges"}
      <= seen.get("checks", set()), str(sorted(seen.get("checks", []))))
check("the memory cache says what is used now",
      "used" in seen.get("cache", ""), repr(seen.get("cache")))
i = w._new_box({a: (lo + 0.3 * (hi - lo), lo + 0.6 * (hi - lo))
                for a, (lo, hi) in ((a, w.image.extent(a)) for a in "zyx")})
w._refresh(select=i)
pump(1)
check("after OK the Ranges part is shown",
      not w.sections["ranges"].isHidden())
check("no warning line for a plain region", w.warning_label.isHidden(),
      repr(w.warning_label.text()))
window.grab().save(str(OUT / "ranges_shown.png"))

# --- 3. Levels: the pointer readout is a tooltip (item 4c) ------------------------------
levels = w.levels
section = w.sections.get("levels")
if section is not None:
    section.set_open(True)
canvas = levels.canvas
parent = canvas.parentWidget()           # scroll the panel to the histogram
while parent is not None and not hasattr(parent, "ensureWidgetVisible"):
    parent = parent.parentWidget()
if parent is not None:
    parent.ensureWidgetVisible(canvas)
canvas.draw()
pump(1)
dpr = canvas.devicePixelRatioF()
x = levels.ax.transData.transform((levels.limits[1], 0))[0] / dpr
QToolTip.hideText()
if point_at(canvas, 0.5, 0.5):
    QCursor.setPos(canvas.mapToGlobal(QPoint(int(x), canvas.height() // 2)))
    pump(1)
    tip = QToolTip.text() if QToolTip.isVisible() else ""
    check("Levels: near the upper limit line, a tooltip names it",
          tip.startswith("upper limit ") and tip.endswith("drag to change"),
          repr(tip))
    screen_grab(canvas, OUT / "levels_tooltip.png")
else:
    check("Levels: the histogram is under the pointer (another window "
          "covers it: move it away and run again)", False)

# --- 4. The status bar: positions and values in every 2D view (9c) -----------------------
image = w.image
labels = image.channel_labels or ["image"]
for name in ("XY", "XZ", "YZ"):
    native = ortho._qt_viewers[name].canvas.native
    on_view = point_at(native, 0.45, 0.5) and point_at(native, 0.55, 0.5)
    if not on_view:
        check(f"mouse over {name}: the window is on top (another window "
              "covers it: move it away and run again)", False)
        continue
    status = viewer.status
    text = status.get("coordinates", "") if isinstance(status, dict) else ""
    view = ortho.views[name]
    layer = next(lay for lay in view.channel_layers if lay.visible)
    level = layer.vc_levels[min(layer.data_level, len(layer.vc_levels) - 1)]
    check(f"mouse over {name}: z, y, x, the unit once, every channel",
          all(f"{a} " in text for a in "zyx") and text.count(" µm") == 1
          and " · " in text
          and all(f"{label} " in text.split(" · ")[1] for label in labels),
          repr(text))
    check(f"mouse over {name}: the level named only when not 0 "
          f"(shows level {level})",
          ("(level " in text) == (level != 0), repr(text))
    if name in ("XY", "XZ"):
        viewer.screenshot(str(OUT / f"status_bar_{name.lower()}.png"),
                          canvas_only=False)

# --- 5. The 3D view's short tip (item 4d) ------------------------------------------
w.show_3d_check.setChecked(True)
pump(5)
native = ortho._qt_viewers["3D"].canvas.native
check("the 3D view's tip is the short one about its dots",
      native.toolTip() == ov.TIP_3D
      and sentences(ov.TIP_3D) <= MAX_SENTENCES, repr(native.toolTip()))

# --- 6. Tooltips short (item 12) --------------------------------------------------
long_tips = [(type(widget).__name__, widget.toolTip())
             for widget in [w, *w.findChildren(QWidget)]
             if widget.toolTip() and (sentences(widget.toolTip())
                                      > MAX_SENTENCES or len(
                                          widget.toolTip()) > MAX_CHARACTERS)]
check("no tooltip of the panel over 2 sentences or 200 characters",
      not long_tips, str(long_tips[:3]))

QCursor.setPos(pointer_before)
print(f"\n{sum(results)} of {len(results)} checks passed.")
if messages:
    print("messages:", messages)
pump(1)
QApplication.instance().closeAllWindows()
pump(1)
