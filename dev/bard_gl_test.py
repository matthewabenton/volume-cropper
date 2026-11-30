"""Can napari draw on this Linux desktop, the way Volume Cropper starts it?
A check for BARD (EMBL's remote desktop), 0.23.3. bard_gl_test.sh runs it
in each MODE and prints a short report.

    QT_XCB_GL_INTEGRATION=xcb_egl python dev/bard_gl_test.py MODE [--hidden]

MODE:
  none    napari without the tool's fix. Where Qt draws through EGL (no
          graphics card), napari 0.9.2 with PyOpenGL 3.1.10 crashes at its
          first drawing ("no valid context").
  tool    with the tool's fix, as the window and volume_cropper.sh --napari
          start (volume_cropper/opengl_egl.py: PyOpenGL asks Qt which
          OpenGL context is current); it says whether the fix was needed.
  points  napari's own fallback for computers where PyOpenGL cannot draw
          (vispy refuses "gl+", points are drawn the simpler way): the
          alternative to the fix, for comparison.
--hidden: no window. Only to check this script elsewhere: a hidden napari
window has no OpenGL context, so its pictures are black.

It shows a small synthetic volume with two points, in 2D, then in 3D,
takes a picture of the canvas each time, prints one line per step, then
"RESULT: ...". The window closes by itself. On BARD on 2026-11-27 (without
a graphics card): none crashed; the fix (then a test of its own) and the
fallback drew the same pictures.
"""
import sys
import traceback
from pathlib import Path

MODE = sys.argv[1] if len(sys.argv) > 1 else "tool"
HIDDEN = "--hidden" in sys.argv
if MODE not in ("none", "tool", "points"):
    sys.exit(f"unknown mode {MODE!r}: none, tool or points")


def say(text):
    print(text, flush=True)


# The fix or the fallback must be in place before napari is imported.
if MODE == "tool":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from volume_cropper import opengl_egl
    say(f"fix: {'applied' if opengl_egl.set_up() else 'not needed here'}")
elif MODE == "points":
    # napari asks vispy for "gl+" (PyOpenGL) once, when it loads its code
    # for points; if vispy refuses, napari logs a warning and draws points
    # the simpler way. Here vispy refuses gl+ only.
    import vispy

    _vispy_use = vispy.use

    def _use_without_gl_plus(app=None, gl=None):
        if gl == "gl+":
            raise RuntimeError("gl+ switched off for this test")
        return _vispy_use(app=app, gl=gl)

    vispy.use = _use_without_gl_plus

import numpy as np                                    # noqa: E402
import napari                                         # noqa: E402
from napari._vispy.visuals import markers             # noqa: E402
from OpenGL import platform as gl_platform            # noqa: E402
from qtpy.QtCore import QTimer                        # noqa: E402
from qtpy.QtWidgets import QApplication               # noqa: E402
from vispy.gloo import gl                             # noqa: E402

say(f"mode {MODE}: PyOpenGL platform "
    f"{type(gl_platform.PLATFORM).__name__}, vispy draws via "
    f"{gl.current_backend.__name__.rsplit('.', 1)[-1]}, napari points "
    f"{markers.rendering_method}")

# A synthetic volume: a bright ball in dim noise (z, y, x), and two points
# in its middle plane, which the 2D view shows.
z, y, x = np.mgrid[:32, :64, :64]
volume = 0.2 * np.random.default_rng(0).random((32, 64, 64))
volume[(z - 16) ** 2 + (y - 32) ** 2 + (x - 32) ** 2 < 12 ** 2] += 0.8
volume = volume.astype(np.float32)

viewer = napari.Viewer(show=not HIDDEN)
viewer.add_image(volume, name="volume", colormap="green",
                 contrast_limits=(0, 1))
viewer.add_points([[16, 20, 20], [16, 44, 44]], size=6, symbol="x",
                  face_color="magenta", name="points")
viewer.dims.set_current_step(0, 16)
results = []


def picture(step):
    """Take a picture of the canvas: is the volume there (green), and are
    the points (magenta)?"""
    try:
        shot = viewer.screenshot(canvas_only=True, flash=False)
        green = float(shot[..., 1].mean())
        magenta = int(((shot[..., 0] > 150) & (shot[..., 2] > 150)).sum())
        image_ok, points_ok = green > 5, magenta > 0
        say(f"{step}: picture {shot.shape[1]}x{shot.shape[0]}, mean green "
            f"{green:.1f}, magenta pixels {magenta} -> image "
            f"{'drawn' if image_ok else 'NOT DRAWN'}, points "
            f"{'drawn' if points_ok else 'NOT DRAWN'}")
        results.append(image_ok and points_ok)
    except Exception as error:                        # noqa: BLE001
        say(f"{step}: FAILED: {type(error).__name__}: {error}")
        traceback.print_exc()
        results.append(False)


def step_2d():
    picture("2D")
    viewer.dims.ndisplay = 3                          # the 3D view (volume)
    QTimer.singleShot(2000, step_3d)


def step_3d():
    picture("3D")
    QTimer.singleShot(500, finish)


def finish():
    viewer.close()
    QApplication.instance().quit()   # a hidden window's close does not


QTimer.singleShot(2000, step_2d)
napari.run(force=True)
ok = len(results) == 2 and all(results)
say(f"RESULT: {MODE}: {'OK, napari drew in 2D and 3D' if ok else 'FAILED'}")
sys.exit(0 if ok else 1)
