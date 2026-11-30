"""Shared setup and fixtures for the tests (python -m pytest).

pytest reads this file before it imports any test module.

- The tests never use (or change) the user's own settings
  (~/.volume_cropper/settings.json, 0.16.0): the whole run gets a fresh
  settings file of its own, in a temporary folder.
- qapp: pytest-qt's Qt application is napari's (napari.qt.get_qapp), which
  sets napari's OpenGL options before the application starts.
- make_viewer: napari's make_napari_viewer, which closes the viewers after
  the test and checks that none of napari's QtViewers is left; this one
  first closes them itself and lets Qt delete them (see _settle).
- tool_window: opens hidden Volume Cropper windows on such viewers.

pytest-qt's qtbot (qtbot.wait, qtbot.waitUntil) lets Qt work while a test
waits, for a fixed time or until a condition holds.
"""
import gc
import os
import tempfile
import weakref

import pytest

if "VOLUME_CROPPER_SETTINGS" not in os.environ:
    os.environ["VOLUME_CROPPER_SETTINGS"] = os.path.join(
        tempfile.mkdtemp(prefix="vc_test_settings_"), "settings.json")


@pytest.fixture(scope="session")
def qapp():
    """The Qt application for pytest-qt: napari's own."""
    from napari.qt import get_qapp
    return get_qapp()


def _settle(qtbot, qapp, rounds=3):
    """Let Qt's event loop run a few times, collecting garbage between.
    Qt deletes a closed window the next time its event loop runs (in the
    program at once; a test has no running event loop), and a window that
    had an image is freed only step by step (measured: right after
    closing, the window's four napari viewers are still there; after
    these rounds, none). Work still running in Qt's thread pool (napari's
    thread_worker, e.g. a crop or a TIFF being written) is let finish
    first: it holds on to the window until it ends."""
    from qtpy.QtCore import QEvent, QThreadPool
    QThreadPool.globalInstance().waitForDone(30_000)
    for _ in range(rounds):
        qtbot.wait(100)
        qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        gc.collect()


@pytest.fixture
def make_viewer(make_napari_viewer, qtbot, qapp):
    """A function that makes a hidden napari viewer (napari.Viewer's
    arguments) with napari's make_napari_viewer. After the test it closes
    the viewers still open and lets Qt delete them, before napari checks
    that none is left. It holds them only weakly, as napari does: a test
    that closes a viewer and lets it go can check that it is freed."""
    viewers = weakref.WeakSet()

    def make(**kwargs):
        viewer = make_napari_viewer(**kwargs)
        viewers.add(viewer)
        return viewer

    yield make
    # (pop, not "for viewer in viewers": a for loop's variable would keep
    # the last viewer, and so its window, alive during napari's check)
    while viewers:
        viewers.pop().close()
    _settle(qtbot, qapp)


@pytest.fixture
def tool_window(make_viewer):
    """A function that opens a hidden Volume Cropper window, as
    crop_gui.open_window does (same arguments, without `show`), and returns
    (viewer, panel). The windows are closed after the test."""
    from volume_cropper import core as vc
    from volume_cropper import crop_gui

    def open_tool(path=None, **kwargs):
        viewer = make_viewer(title=f"Volume Cropper {vc.__version__}")
        return crop_gui.open_window(path, viewer=viewer, **kwargs)

    return open_tool
