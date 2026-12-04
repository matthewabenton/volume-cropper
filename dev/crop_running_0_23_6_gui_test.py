"""0.23.6 in a VISIBLE window: no other image while a crop runs (the review
of 0.23.5), on synthetic data only (the demo embryo image packed into an
.ozx, and a test image).

Usage: python crop_running_0_23_6_gui_test.py OUT_DIR   (a scratch folder: its outputs are replaced)
Tests the folder in VC_TOOL (default: the tool folder this script is in). Checks:
- a crop says why when there is nothing to crop (no region; 0.24.0: no
  region ticked in the crop window);
- while a crop of a zipped image (.ozx) runs: Open... and "What to load..."
  are off, the two crop buttons too (0.24.0), Cancel is on;
- opening another image and "What to load" are refused with the message
  "A crop is running", and the image stays the same;
- the regions can still be edited during the crop (a new region), and
  that does not change the crop under way;
- the crop finishes, checked OK (its zip file was not closed under it);
- afterwards Open... and "What to load..." are on again, and another image
  opens.
Saves crop_running.png (the window during the crop). The script answers
every dialog itself.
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
sys.path.insert(1, str(Path(sys.path[0]) / "tests"))  # its test helpers
from qtpy.QtWidgets import QApplication  # noqa: E402

from volume_cropper import crop_gui  # noqa: E402
from volume_cropper import load_dialog  # noqa: E402
from volume_cropper import core as vc  # noqa: E402
from test_volume_cropper import make_test_image  # noqa: E402

DEMO = TOOL.parent / "volume_cropper_demo_data" / "embryo_tissue_demo.zarr"
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
shutil.rmtree(OUT / "crops", ignore_errors=True)
results, messages, told = [], [], []


def pump(s):
    end = time.time() + s
    while time.time() < end:
        QApplication.instance().processEvents()
        time.sleep(0.02)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}", flush=True)


crop_gui.QMessageBox.warning = staticmethod(
    lambda *a, **k: messages.append(a[1:3]))
crop_gui.QMessageBox.critical = staticmethod(
    lambda *a, **k: messages.append(a[1:3]))
crop_gui.QMessageBox.information = staticmethod(
    lambda *a, **k: told.append(a[1:3]))
crop_gui._confirm = lambda *a: True
load_dialog.LoadDialog.exec = lambda self: 1     # "What to load": accepted

ozx = OUT / "embryo_tissue_demo.ozx"
if not ozx.exists():
    vc.pack_zip(DEMO, ozx)
other = OUT / "other.zarr"
if not other.exists():
    make_test_image(other)

viewer, w = crop_gui.open_window(show=True)
viewer.window._qt_window.resize(1600, 1000)
w._may_discard_boxes = lambda action: True
pump(2)
w.open_image(ozx)
pump(4)
first = w.image
w.output_folder = str(OUT / "crops")

# --- 1. Nothing to crop ------------------------------------------------------------------
w.boxes = []
w._refresh()
w.crop("zarr")
check("no region: says so", told and told[-1][1].startswith(
    "Draw a crop region first"), str(told[-1:]))
w.boxes = [vc.CropBox("whole", {a: first.extent(a) for a in "zyx"})]
w._refresh()
w.box_list.setCurrentRow(-1)
# (0.24.0) the crop window with no region ticked
w.start_crop(w.crop_request("zarr", regions=[]))
check("none ticked: says so", told[-1][1].startswith(
    "Tick a crop region first"), str(told[-1:]))
told.clear()

# --- 2. During a crop of the .ozx ---------------------------------------------------------
w._refresh(select=0)
w.crop("zarr")
pump(0.3)
running = w._busy
check("the crop is running (else the next checks mean nothing)", running)
check("during the crop: Open and What to load off, Cancel on",
      not w.open_button.isEnabled() and not w.load_button.isEnabled()
      and not w.zarr_button.isEnabled() and not w.tiff_button.isEnabled()
      and w.cancel_button.isEnabled())
viewer.screenshot(str(OUT / "crop_running.png"), canvas_only=False)
w.open_image(other)
w._change_what_to_load()
check("Open and What to load refused with a message, image unchanged",
      [t[0] for t in told] == ["A crop is running"] * 2 and w.image is first,
      str(told))
w._add_box()
check("regions can still be edited during the crop", len(w.boxes) == 2)
end = time.time() + 300
while w._busy and time.time() < end:
    pump(0.2)
pump(0.5)
crop = OUT / "crops" / "embryo_tissue_demo_whole.ozx"
check("the crop finished, checked OK (its zip was not closed under it)",
      crop.is_file() and (bool(w.last_results) and not any(r.problems for r in w.last_results)) and not messages,
      w.status.text().replace("\n", " | ")[:200] + f" {messages}")

# --- 3. Afterwards ------------------------------------------------------------------------
check("afterwards Open and What to load are on again",
      w.open_button.isEnabled() and w.load_button.isEnabled())
w.open_image(other)
pump(3)
check("another image opens", w.image is not first
      and w.image.path.name == "other.zarr", str(w.image.path))

print(f"\n{sum(results)} of {len(results)} checks passed.")
if messages:
    print("messages:", messages)
pump(1)
QApplication.instance().closeAllWindows()
pump(1)
