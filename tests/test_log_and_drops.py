"""(0.26.0) Images that reach the window another way, and the log file.

- A file dropped onto the window (any of the four views) opens in Volume
  Cropper, not with napari's own reader (a colleague dropped an .ome.zarr
  onto the window: napari opened it, the panel never knew, and Levels and
  New region did nothing).
- An image napari opens itself (its File menu) is offered to the panel,
  with the reason.
- The log file: a header, the Terminal's lines, napari's pop-ups with
  their traceback, message boxes; renamed when too large; switched on by
  the setting or --log, and off again.

Run with:  python -m pytest tests/test_log_and_drops.py   (env volume_cropper_dev)
"""

import sys
from pathlib import Path

import numpy as np
import pytest

from test_volume_cropper import make_test_image
from volume_cropper import log_file


@pytest.fixture
def log_folder(tmp_path, monkeypatch):
    """The settings (and so the log) in this test's own folder; the log is
    switched off again after the test, whatever happened."""
    monkeypatch.setenv("VOLUME_CROPPER_SETTINGS",
                       str(tmp_path / "settings.json"))
    yield tmp_path
    log_file.stop()


from qtpy.QtWidgets import QWidget  # noqa: E402


def _drop(target, paths, qtbot, taken=True):
    """Drag files onto a widget and drop them, as the file manager does
    (Qt's drag events, sent straight to the widget); taken: check that the
    widget took them."""
    from qtpy.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
    from qtpy.QtGui import QDragEnterEvent, QDropEvent
    from qtpy.QtWidgets import QApplication
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    action = Qt.DropAction.CopyAction
    button = Qt.MouseButton.LeftButton
    none = Qt.KeyboardModifier.NoModifier
    enter = QDragEnterEvent(QPoint(10, 10), action, mime, button, none)
    QApplication.sendEvent(target, enter)
    assert enter.isAccepted() or not taken
    drop = QDropEvent(QPointF(10, 10), action, mime, button, none)
    QApplication.sendEvent(target, drop)
    assert drop.isAccepted() or not taken
    qtbot.wait(50)


def test_a_dropped_file_opens_in_volume_cropper(tool_window, qtbot,
                                                monkeypatch, tmp_path):
    """Dropped onto the XY view (napari's own widget) or onto a side view
    (XZ: napari would have opened it into that view's hidden viewer), the
    file goes to the panel's Open (with "What to load"), and napari adds
    no layer. Of several items, the first opens and the status says so.
    The same for EVERY widget of the window that accepts drops (Qt hands a
    drop to the one under the pointer): among them napari's welcome screen
    over the empty XY view, which took the user's drop to napari's reader
    in 0.26.0's first version (the user's report of 2026-12-15)."""
    from volume_cropper import crop_gui
    viewer, panel = tool_window()
    opened = []
    # (patched on the class: a function put on the panel itself would make
    # the panel refer to itself, and napari's leak check finds it left)
    monkeypatch.setattr(crop_gui.CropWidget, "open_image",
                        lambda self, path, *args, **kwargs:
                        opened.append((path, kwargs)))
    # napari's own opening of a drop, recorded instead of done: without
    # the fix it would open a reader dialog and the test would hang
    from napari._qt.qt_viewer import QtViewer
    napari_opened = []
    monkeypatch.setattr(QtViewer, "_qt_open",
                        lambda self, *args, **kwargs:
                        napari_opened.append(args))
    image = tmp_path / "dropped.ome.zarr"
    image.mkdir()
    layers_before = len(viewer.layers)
    _drop(viewer.window._qt_viewer, [image], qtbot)
    assert not napari_opened                     # napari did not take it
    qtbot.waitUntil(lambda: len(opened) == 1, timeout=3000)
    assert Path(opened[0][0]) == image
    assert opened[0][1].get("ask") is True
    _drop(panel.ortho._qt_viewers["XZ"], [image, tmp_path / "other.tif"],
          qtbot)
    qtbot.waitUntil(lambda: len(opened) == 2, timeout=3000)
    assert "only the first one" in panel.status.text()
    assert not napari_opened
    window = viewer.window._qt_window
    targets = [w for w in window.findChildren(QWidget) if w.acceptDrops()]
    assert viewer.window._qt_viewer._welcome_widget in targets
    for target in targets:
        _drop(target, [image], qtbot)
    qtbot.waitUntil(lambda: len(opened) == 2 + len(targets), timeout=5000)
    assert not napari_opened
    assert len(viewer.layers) == layers_before          # napari read nothing
    for name in ("XZ", "YZ", "3D"):          # nothing read into them
        assert all(layer.source.path is None
                   for layer in panel.ortho.views[name].model.layers)


def test_an_image_napari_opened_is_offered_to_the_panel(
        tool_window, qtbot, monkeypatch, tmp_path):
    """A layer napari read from a file (here as napari-ome-zarr would)
    leads to the question "Open the file itself?", which says why it is
    asked; "Open the file" opens it in the panel. The panel's own layers
    (no reader) ask nothing."""
    from napari.layers._source import layer_source
    from volume_cropper import crop_gui
    image = tmp_path / "napari_opened.zarr"
    make_test_image(image, shape0=(1, 4, 20, 20), factors=[(1, 1, 1, 1)])
    viewer, panel = tool_window()
    questions, opened = [], []

    def answer(parent, title, text, options):
        questions.append((title, text))
        return "Open the file"

    monkeypatch.setattr(crop_gui, "_choose", answer)
    monkeypatch.setattr(crop_gui.CropWidget, "open_image",
                        lambda self, path, *args, **kwargs:
                        opened.append(path))
    viewer.add_image(np.zeros((5, 5)), name="the panel's own")   # no reader
    qtbot.wait(100)
    assert not questions
    with layer_source(path=str(image), reader_plugin="napari-ome-zarr"):
        viewer.add_image(np.zeros((5, 5)), name="c0")
        viewer.add_image(np.zeros((5, 5)), name="c1")
    qtbot.waitUntil(lambda: bool(opened), timeout=3000)
    assert len(questions) == 1                  # once for both channels
    title, text = questions[0]
    assert title == "Open the file itself?"
    assert "napari opened c0, c1 itself" in text
    assert Path(opened[0]) == image


def test_the_log_file(log_folder, qtbot, capsys):
    """The log, next to the settings: a header with the version and the
    command line, napari's system information (once the Qt application
    runs), the Terminal's lines (still shown in the Terminal), napari's
    error pop-ups with their traceback, message boxes; stop() puts the
    Terminal back. A log larger than MAX_BYTES is renamed at the start."""
    from napari.utils.notifications import ErrorNotification
    from qtpy.QtWidgets import QMessageBox
    from volume_cropper import core as vc
    path = log_file.start()
    assert path == log_folder / "volume_cropper.log"
    assert log_file.is_on() and log_file.current_path() == path
    qtbot.waitUntil(lambda: "napari --info" in path.read_text("utf-8"),
                    timeout=10000)
    print("a line printed in the Terminal")
    assert "a line printed" in capsys.readouterr().out      # still shown
    try:
        raise ValueError("something broke")
    except ValueError as err:
        log_file._log_notification(ErrorNotification(err))
    box = QMessageBox(QMessageBox.Icon.Warning, "A title", "A message text")
    box.show()
    qtbot.wait(50)
    box.close()
    from qtpy.QtWidgets import QDialog
    dialog = QDialog()
    dialog.setWindowTitle("A dialog")
    dialog.show()
    qtbot.wait(50)
    dialog.close()
    class Taker(QWidget):
        """Takes drops itself, as napari's widgets do (Qt delivers a drop
        only to a widget that took the drag as it entered)."""

        def dragEnterEvent(self, event):
            event.accept()

        def dropEvent(self, event):
            event.accept()

    taker = Taker()                   # a drop the tool does nothing with
    taker.setWindowTitle("Somewhere else")
    taker.setAcceptDrops(True)
    _drop(taker, [log_folder / "a dropped file.zarr"], qtbot)
    log_file.stop()
    assert not log_file.is_on()
    assert not isinstance(sys.stdout, log_file._Tee)
    text = path.read_text("utf-8")
    assert f"Volume Cropper {vc.__version__}, log started" in text
    assert "Command line:" in text
    assert "[terminal] a line printed in the Terminal" in text
    assert "napari pop-up (error)" in text and "something broke" in text
    assert "Traceback" in text or "raise ValueError" in text
    assert "Message box 'A title': A message text" in text
    assert "Dialog 'A dialog' shown (QDialog)" in text
    assert "Drop onto Taker in the window 'Somewhere else':" in text
    assert "a dropped file.zarr" in text
    assert text.rstrip().endswith("Log switched off.")
    # too large: renamed, and a new log begins
    log_file.MAX_BYTES, saved = 10, log_file.MAX_BYTES
    try:
        log_file.start()
        log_file.stop()
    finally:
        log_file.MAX_BYTES = saved
    assert (log_folder / "volume_cropper.previous.log").read_text(
        "utf-8") == text
    assert "something broke" not in path.read_text("utf-8")


def test_log_switched_on_by_setting_or_command_line(
        log_folder, monkeypatch, tool_window, capsys):
    """The Settings tick ("log_file", off at first) starts the log when a
    window opens; --log starts it for one session; --version prints the
    version."""
    from volume_cropper import crop_gui, settings
    from volume_cropper import core as vc
    assert settings.load()["log_file"] is False
    dialog = crop_gui.SettingsDialog()
    dialog.checks["log_file"].setChecked(True)
    assert dialog.values()["log_file"] is True
    dialog.deleteLater()
    settings.save({**settings.load(), "log_file": True})
    tool_window()
    assert log_file.is_on()
    log_file.stop()
    settings.save({**settings.load(), "log_file": False})
    monkeypatch.setattr(crop_gui, "open_window", lambda *a, **k: None)
    monkeypatch.setattr(crop_gui.napari, "run", lambda: None)
    # (main turns on Python's crash report, which needs a real Terminal;
    # pytest's stand-in for it has none)
    monkeypatch.setattr(crop_gui.faulthandler, "enable", lambda **k: None)
    crop_gui.main(["--log"])
    assert log_file.is_on()
    assert "Log file:" in capsys.readouterr().out
    log_file.stop()
    with pytest.raises(SystemExit):
        crop_gui.main(["--version"])
    assert f"Volume Cropper {vc.__version__}" in capsys.readouterr().out
