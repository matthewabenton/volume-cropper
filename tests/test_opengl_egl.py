"""Tests of the fix for OpenGL through EGL (0.23.3, volume_cropper/
opengl_egl.py). On Linux desktops without a graphics card (BARD), Qt draws
through EGL; napari draws through PyOpenGL, which asked GLX for the current
context, found none, and nothing was drawn. The fix makes PyOpenGL ask Qt.
Run with ``python run_all_tests.py opengl`` (or this file alone; no window
is shown). They check that:
- the fix is applied only on Linux with Qt's EGL route, nowhere else, and
  a failure to apply it is reported, not raised;
- with the fix, PyOpenGL finds no context while none is current (and
  refuses as before) and exactly Qt's context while that one is current,
  by every name PyOpenGL looks it up by, and keeps data for it (the call
  that failed on BARD). This fails if a newer PyOpenGL looks up the
  current context some other way;
- the window's and napari's start files apply the fix before napari is
  imported, volume_cropper.sh --napari starts napari through its file,
  and that file starts napari.
"""

# The tool's package (volume_cropper/) is in the tool folder, one level up
# from this tests folder, so that folder goes first on the import path.
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import contextlib
import io
import os
import subprocess
import tempfile

from napari.qt import get_qapp       # (napari's: its OpenGL settings first)
from qtpy import sip
from qtpy.QtGui import QOffscreenSurface, QOpenGLContext

from volume_cropper import opengl_egl

TOOL = Path(__file__).resolve().parents[1]
_MISSING = object()


def test_only_where_qt_draws_through_egl():
    egl = {"QT_XCB_GL_INTEGRATION": "xcb_egl"}
    assert opengl_egl.needed("linux", egl)
    assert not opengl_egl.needed("linux", {})               # GLX (vglrun)
    assert not opengl_egl.needed("linux",
                                 {"QT_XCB_GL_INTEGRATION": "xcb_glx"})
    assert not opengl_egl.needed("win32", egl)
    assert not opengl_egl.needed("darwin", egl)
    if not opengl_egl.needed():          # this computer, as it is
        from OpenGL import platform
        before = [getattr(platform, name) for name in opengl_egl._NAMES]
        assert opengl_egl.set_up() is False
        assert [getattr(platform, name)
                for name in opengl_egl._NAMES] == before


def test_a_failure_is_reported_not_raised():
    def broken():
        raise ImportError("no sip here")

    needed, use = opengl_egl.needed, opengl_egl.use_qt_context
    try:
        opengl_egl.needed = lambda: True
        opengl_egl.use_qt_context = broken
        printed = io.StringIO()
        with contextlib.redirect_stderr(printed):
            assert opengl_egl.set_up() is False
        assert "could not let PyOpenGL use Qt's OpenGL context" in \
            printed.getvalue(), printed.getvalue()
    finally:
        opengl_egl.needed, opengl_egl.use_qt_context = needed, use


def test_pyopengl_finds_qts_context():
    from OpenGL import GL, contextdata, error, platform
    get_qapp()
    surface = QOffscreenSurface()        # a context without a window
    surface.create()
    context = QOpenGLContext()
    assert context.create(), "no OpenGL context on this computer"
    # PyOpenGL's own lookups, to put back afterwards: the other tests run
    # in the same Python.
    saved = {name: (getattr(platform, name),
                    vars(platform.PLATFORM).get(name, _MISSING))
             for name in opengl_egl._NAMES}
    try:
        opengl_egl.use_qt_context()
        opengl_egl.use_qt_context()      # twice: no harm
        lookups = [platform.GetCurrentContext,
                   platform.CurrentContextIsValid,
                   platform.PLATFORM.GetCurrentContext,
                   platform.PLATFORM.CurrentContextIsValid]
        # No context current: PyOpenGL refuses, as before.
        context.doneCurrent()
        assert [look() for look in lookups] == [0, 0, 0, 0]
        try:
            contextdata.getContext()
        except error.Error as refused:
            assert "no valid context" in str(refused), refused
        else:
            raise AssertionError("PyOpenGL found a context; none is current")
        # Qt's context current: PyOpenGL finds that one, by every name.
        assert context.makeCurrent(surface)
        number = sip.unwrapinstance(context)
        assert number != 0
        assert [look() for look in lookups] == [number] * 4
        assert contextdata.getContext() == number
        # glVertexAttribPointer, which failed on BARD, keeps data like this
        marker = object()
        contextdata.setValue("volume_cropper_test", marker)
        assert contextdata.getValue("volume_cropper_test") is marker
        contextdata.delValue("volume_cropper_test")
        assert GL.glGetString(GL.GL_VERSION)     # OpenGL answers in it
        context.doneCurrent()
        assert platform.GetCurrentContext() == 0
    finally:
        context.doneCurrent()
        for name, (module_value, platform_value) in saved.items():
            setattr(platform, name, module_value)
            if platform_value is not _MISSING:
                setattr(platform.PLATFORM, name, platform_value)
            elif name in vars(platform.PLATFORM):
                delattr(platform.PLATFORM, name)


def test_start_files_apply_the_fix_before_napari():
    package = TOOL / "volume_cropper"
    for name, napari_import in (
            ("__main__.py", "from volume_cropper.crop_gui import main"),
            ("start_napari.py", "from napari.__main__ import main")):
        text = (package / name).read_text(encoding="utf-8")
        assert (text.index("opengl_egl.set_up()")
                < text.index(napari_import)), name
    sh = (TOOL / "volume_cropper.sh").read_text(encoding="utf-8")
    assert 'run=("$here/volume_cropper/start_napari.py")' in sh
    assert "-m napari" not in sh
    # The file starts napari (here only its version: no window).
    with tempfile.TemporaryDirectory() as tmp:
        done = subprocess.run(
            [sys.executable, str(package / "start_napari.py"), "--version"],
            capture_output=True, text=True, cwd=tmp, timeout=300,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.startswith("napari version "), done.stdout


if __name__ == "__main__":
    import run_all_tests
    raise SystemExit(run_all_tests.run(["opengl"]))
