"""0.26.0 The log file and images that reach the window another way, in a
VISIBLE window, on the synthetic embryo demo only
(embryo_tissue_demo.zarr, read, never written).

Usage: python log_drop_0_26_gui_check.py OUT_DIR   (a scratch folder: its log and settings are replaced)
Tests the folder in VC_TOOL (default: the tool folder this script is in).
Checks:
- the log, started as --log does before the window: napari's system
  information (with OpenGL) is written once the window runs, without a
  crash (it opens a small hidden OpenGL canvas beside the four views);
- (the user's report of 2026-12-15) the demo dropped onto the middle of
  the empty XY view, onto the widget Qt itself would hand the drop to (the
  one under the pointer that accepts drops: napari's welcome screen),
  opens in the panel: an image, Levels usable, New region makes a region;
  napari reads nothing itself;
- with the image open, a drop onto every widget of the window that
  accepts drops goes to the panel;
- the same image added to napari as its File menu would (napari-ome-zarr
  as the reader) leads to the question "Open the file itself?", and the
  answer opens it in the panel again;
- the log has the lines of all this ("Dropped", "Opening", "Opened",
  the question as a message box).
Own settings file in OUT_DIR.
"""
import faulthandler
import os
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
# reads or changes the user's own settings (nor its log); set before the
# tool is imported.
(OUT / "settings.json").unlink(missing_ok=True)
(OUT / "volume_cropper.log").unlink(missing_ok=True)
os.environ["VOLUME_CROPPER_SETTINGS"] = str(OUT / "settings.json")
import numpy as np  # noqa: E402
from qtpy.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl  # noqa: E402
from qtpy.QtGui import QDragEnterEvent, QDropEvent  # noqa: E402
from qtpy.QtWidgets import QApplication, QMessageBox, QWidget  # noqa: E402

from volume_cropper import crop_gui  # noqa: E402
from volume_cropper import load_dialog  # noqa: E402
from volume_cropper import log_file  # noqa: E402

DEMO = TOOL.parent / "volume_cropper_demo_data" / "embryo_tissue_demo.zarr"
results = []


def pump(s):
    end = time.time() + s
    while time.time() < end:
        QApplication.instance().processEvents()
        time.sleep(0.02)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}", flush=True)


def target_at(widget):
    """The widget Qt would hand a drop over the middle of `widget` to: the
    one under that point, or its nearest parent that accepts drops."""
    point = widget.mapToGlobal(widget.rect().center())
    target = QApplication.widgetAt(point)
    while target is not None and not target.acceptDrops():
        target = target.parentWidget()
    return target


def drop(target, path):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path))])
    action, button = Qt.DropAction.CopyAction, Qt.MouseButton.LeftButton
    none = Qt.KeyboardModifier.NoModifier
    enter = QDragEnterEvent(QPoint(20, 20), action, mime, button, none)
    QApplication.sendEvent(target, enter)
    event = QDropEvent(QPointF(20, 20), action, mime, button, none)
    QApplication.sendEvent(target, event)
    return enter.isAccepted() and event.isAccepted()


def answer_open_the_file(parent, title, text, options):
    """The question about the image napari opened: shown for a moment
    (so that the log's message-box watcher sees it), then answered."""
    questions.append((title, text))
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.show()
    pump(0.5)
    box.close()
    return "Open the file"


if not DEMO.exists():
    print(f"FAIL the demo is missing: {DEMO}", flush=True)
    sys.exit(1)
load_dialog.LoadDialog.exec = lambda self: 1     # "What to load": accepted
questions = []
crop_gui._choose = answer_open_the_file
log_path = log_file.start()                      # as --log does
viewer, w = crop_gui.open_window(show=True)
window = viewer.window._qt_window
area = QApplication.primaryScreen().availableGeometry()
window.resize(min(1600, area.width() - 40), min(1000, area.height() - 80))
window.move(area.topLeft())
window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
window.show()
w._may_discard_boxes = lambda action: True
pump(3)
text = log_path.read_text("utf-8")
check("log: napari's system information, with OpenGL",
      "napari --info" in text and "GL_MAX_3D_TEXTURE_SIZE" in text,
      f"({log_path.stat().st_size} bytes)")

layers_before = len(viewer.layers)
xy_target = target_at(viewer.window._qt_viewer.canvas.native)
check("over the empty XY view, Qt hands a drop to napari's welcome screen",
      xy_target is viewer.window._qt_viewer._welcome_widget,
      type(xy_target).__name__)
check("the drop there is taken", drop(xy_target, DEMO))
end = time.time() + 60
while time.time() < end and w.image is None:
    pump(0.2)
pump(3)
check("the dropped image opened in the panel",
      w.image is not None and Path(w.image.path) == DEMO)
check("Levels usable", w.levels.min_spin.isEnabled()
      and w.levels.max_spin.isEnabled())
regions = len(w.boxes)
w._new_region()
pump(0.5)
check("New region makes a region", len(w.boxes) == regions + 1)
w._finish_region()
dropped = []
w.open_dropped = dropped.append              # (counted, nothing opened)
targets = [t for t in window.findChildren(QWidget) if t.acceptDrops()]
for target in targets:
    drop(target, DEMO)
pump(1)
del w.open_dropped                           # the method again
check("with the image open, every drop-accepting widget gives the drop "
      "to the panel", len(dropped) == len(targets),
      f"({len(dropped)} of {len(targets)} widgets)")
check("napari read nothing into the side views",
      all(layer.source.path is None
          for name in ("XZ", "YZ", "3D")
          for layer in w.ortho.views[name].model.layers))

from napari.layers._source import layer_source  # noqa: E402
w.image_before = w.image
with layer_source(path=str(DEMO), reader_plugin="napari-ome-zarr"):
    viewer.add_image(np.zeros((8, 8), dtype=np.uint16), name="c0")
end = time.time() + 60
while time.time() < end and w.image is w.image_before:
    pump(0.2)
pump(3)
check("napari's own opening: asked once, 'Open the file itself?'",
      len(questions) == 1 and questions[0][0] == "Open the file itself?"
      and "napari opened c0 itself" in questions[0][1])
check("... and opened in the panel again",
      w.image is not w.image_before and Path(w.image.path) == DEMO)
check("napari's layer is gone (the panel's views replaced it)",
      "c0" not in [layer.name for layer in viewer.layers])

viewer.close()
pump(0.5)
log_file.stop()
text = log_path.read_text("utf-8")
for line in ("Drop onto QtWelcomeWidget in the window",
             "Dropped onto the window", "Opening ", "Opened ",
             "napari added the layer 'c0' (Image)",
             "napari opened layers itself: c0",
             "Message box 'Open the file itself?'", "Log switched off."):
    check(f"log has {line!r}", line in text)
print(f"log: {log_path}", flush=True)
print(f"{sum(results)}/{len(results)} checks passed", flush=True)
sys.exit(0 if all(results) else 1)
