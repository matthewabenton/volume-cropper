#!/usr/bin/env bash
# Can napari draw on this Linux desktop (BARD), the way Volume Cropper starts
# it? Runs dev/bard_gl_test.py through Qt's EGL route (the launcher's choice
# without a graphics card) in each mode: napari without the tool's fix,
# with it, and with napari's own fallback; and, where the desktop has a
# graphics card, with the fix through vglrun (the launcher's choice there).
# Prints a short report to copy back. (dev/bard_gl_check.sh, of 2026-10-23,
# opens an EMPTY window only: it cannot tell whether napari draws.)
#
#   bash dev/bard_gl_test.sh     (environment: VC_ENV, default volume_cropper;
#                                 conda: CONDA_ROOT, default ~/miniforge3)
#
# Each test opens a napari window for about 5 seconds, then closes it.
ulimit -c 0                  # no core-dump files if a test crashes
export LC_ALL=C.UTF-8        # a locale that always exists
export PYTHONDONTWRITEBYTECODE=1
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${CONDA_ROOT:-$HOME/miniforge3}/bin/activate" "${VC_ENV:-volume_cropper}" || exit 1
gpu="$(nvidia-smi -L 2>/dev/null | head -1)"
echo "== desktop: DISPLAY=$DISPLAY, GPU: ${gpu:-none}, vglrun: $(command -v vglrun || echo none)"

# check LABEL MODE COMMAND...: run bard_gl_test.py MODE through COMMAND
check() {
    local label=$1 mode=$2
    shift 2
    local log="/tmp/bard_gl_test_${USER}_${label}.log"
    echo "== $label"
    timeout 120 "$@" python "$here/bard_gl_test.py" "$mode" > "$log" 2>&1
    local status=$?
    # one copy of each line that matters, in order
    grep -E "^(fix|mode|2D|3D|RESULT)|no valid context|Fatal|Segmentation|EGLConfig" "$log" \
        | awk '!seen[$0]++' | head -8 | sed 's/^/   /'
    echo "   exit code $status (full output: $log)"
}
check egl-none none env QT_XCB_GL_INTEGRATION=xcb_egl
check egl-tool tool env QT_XCB_GL_INTEGRATION=xcb_egl
check egl-points points env QT_XCB_GL_INTEGRATION=xcb_egl
if [ -n "$gpu" ] && command -v vglrun >/dev/null; then
    check vgl-tool tool vglrun
fi
echo "== done"
