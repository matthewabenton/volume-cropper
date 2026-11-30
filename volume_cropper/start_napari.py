"""Start napari itself, for its menus with the Volume Cropper plugin.

    python <tool folder>/volume_cropper/start_napari.py [napari's options]

is what ``volume_cropper.sh --napari`` runs (0.23.3; before, it ran
``python -m napari``). It is napari with one fix first: on Linux desktops
without a graphics card, where the launcher lets Qt draw through EGL,
PyOpenGL must ask Qt for the current OpenGL context (opengl_egl.py), or
napari's window cannot draw. Everywhere else it is just napari.
"""
import os
import sys

if not __package__:
    # Started as a file: put the tool folder on sys.path instead of this
    # package folder (as in __main__.py, which explains why).
    _package_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [entry for entry in sys.path
                   if os.path.normcase(os.path.abspath(entry or os.curdir))
                   != os.path.normcase(_package_dir)]
    sys.path.insert(0, os.path.dirname(_package_dir))

from volume_cropper import opengl_egl  # noqa: E402  (after the path fix)

opengl_egl.set_up()                    # before napari is imported

from napari.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
    sys.exit(0)
