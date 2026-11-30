"""Run Volume Cropper's tests with pytest (since 2026-11-30; before, this
was a home-made runner).

Usage, in an environment with the test tools (env/environment-dev.yml):

    python tests/run_all_tests.py              # all tests: python -m pytest
    python tests/run_all_tests.py crop         # only the crop code
    python tests/run_all_tests.py views clipping
    python tests/run_all_tests.py crop -x      # stop at the first failure

The short names below choose test files; options starting with "-" (and
test names such as tests/test_docs.py::test_...) go to pytest as they are,
for example -k WORD to choose tests by name. pytest runs every chosen test,
reports each failure, and ends with exit code 0 only if all passed.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Short name -> test module.
MODULES = {
    "crop": "test_volume_cropper",     # the crop code (no napari needed)
    "files": "test_file_images",       # TIFF files in memory (0.12.0)
    "views": "test_ortho_views",       # the view geometry (needs napari)
    "clipping": "test_napari_clipping",  # napari's 3D clipping (hidden window)
    "plugin": "test_plugin",           # the napari plugin (0.13.0; hidden windows)
    "autocrop": "test_autocrop",       # the Autocropper (0.14.0, experimental)
    "panel": "test_panel",             # the panel's 0.15.0 changes (hidden windows)
    "microscope": "test_microscope_files",  # LIF, CZI, ND2, OIR readers (0.15.0)
    "settings": "test_settings",       # settings, panel parts, layer list (0.16.0)
    "moving": "test_moving",           # regions that move over time (0.17.0)
    "stitching": "test_stitching",     # tile scans stitched (0.17.2)
    "levels": "test_levels",           # the Levels histogram (0.18.0; hidden windows)
    "crop_projection": "test_crop_projection",  # the preview's projection (0.18.0)
    "handles": "test_box_handles",     # the dots that change a region in 3D (0.18.0)
    "formats": "test_formats",         # OME-Zarr 0.6, zipped OME-Zarr, .ozx (0.21.0)
    "docs": "test_docs",               # README.pdf etc. in step (0.22.0)
    "public": "test_public_files",     # no drive folders or addresses (0.23.0)
    "text": "test_qt_text",            # names from files as plain text (0.23.0)
    "opengl": "test_opengl_egl",       # OpenGL through EGL, BARD (0.23.3)
}


def main(args: list[str]) -> int:
    """Run pytest on the chosen test files (all if none); return its exit
    code."""
    try:
        import pytest
    except ImportError:
        print("The tests need pytest and pytest-qt: make the developer "
              "environment of env/environment-dev.yml.")
        return 2
    files, options = [], []
    for arg in args:
        if arg in MODULES:
            files.append(str(HERE / f"{MODULES[arg]}.py"))
        elif arg.startswith("-") or "::" in arg or arg.endswith(".py"):
            options.append(arg)
        else:
            print(f"Unknown: {arg}; choose from {', '.join(MODULES)} (or "
                  f"pass pytest's own options).")
            return 2
    return int(pytest.main(options + (files or [str(HERE)])))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
