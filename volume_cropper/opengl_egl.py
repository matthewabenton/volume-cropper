"""OpenGL through EGL (0.23.3): let PyOpenGL find Qt's drawing context.

On Linux desktops without a graphics card (such as BARD, EMBL's remote
desktop) the X server has no GLX, so volume_cropper.sh lets Qt draw through
EGL instead (QT_XCB_GL_INTEGRATION=xcb_egl, its "egl" route). napari 0.9.2
draws through PyOpenGL (vispy's "gl+", which napari switches on for its
points), and before some calls PyOpenGL asks which OpenGL context (drawing
session) is current, to keep data per context. On Linux it asks GLX,
which knows nothing of Qt's EGL contexts: the answer is "none", and the
window crashed at its first drawing with "Attempt to retrieve context when
no valid context". PyOpenGL only needs a number that names the current
context, so here it asks Qt instead: Qt knows which of its contexts is
current, made through GLX or EGL.

This replaces two functions inside PyOpenGL while the program runs
("monkeypatching"); tests/test_opengl_egl.py fails if a newer PyOpenGL no
longer uses them. Nothing changes on Windows, on a Mac, or on Linux with
GLX (a desktop with a graphics card, through vglrun): set_up() does nothing
there. Checked on BARD on 2026-11-27 (dev/bard_gl_test.sh): without this,
nothing was drawn; with it, the volume and points in 2D and 3D, as on
other computers. Alternatives, and why not: PYOPENGL_PLATFORM=egl makes
PyOpenGL load the system's EGL library before Qt does, and Qt then crashed
("Cannot find EGLConfig"); napari's own fallback (vispy refusing "gl+")
also drew, but changes how napari draws points.
"""
import os
import sys

# PyOpenGL's two names for "the current context" (in OpenGL.platform, and
# on its platform object, where PyOpenGL keeps them once looked up).
_NAMES = ("GetCurrentContext", "CurrentContextIsValid")


def needed(platform: str = sys.platform, environ=os.environ) -> bool:
    """True where Qt draws through EGL on Linux (the launcher's egl route)."""
    return (platform.startswith("linux")
            and environ.get("QT_XCB_GL_INTEGRATION") == "xcb_egl")


def qt_current_context() -> int:
    """The number of Qt's current OpenGL context (its address), or 0."""
    from qtpy import sip
    from qtpy.QtGui import QOpenGLContext

    context = QOpenGLContext.currentContext()
    return 0 if context is None else sip.unwrapinstance(context)


def use_qt_context() -> None:
    """Make PyOpenGL ask Qt for the current context (see above). Call it
    before napari draws, best before napari is imported; calling it twice
    does no harm."""
    from OpenGL import platform

    for name in _NAMES:
        setattr(platform, name, qt_current_context)
        setattr(platform.PLATFORM, name, qt_current_context)


def set_up() -> bool:
    """Apply the fix where it is needed; return whether it was applied.
    A failure is reported, not raised: the window then starts as before."""
    if not needed():
        return False
    try:
        use_qt_context()
    except Exception as error:                      # noqa: BLE001
        print(f"volume_cropper: could not let PyOpenGL use Qt's OpenGL "
              f"context ({type(error).__name__}: {error}); napari may not "
              f"draw", file=sys.stderr)
        return False
    return True
