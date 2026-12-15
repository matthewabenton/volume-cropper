"""0.26.0 Timepoints in the Autocropper and in the crop windows, in a
VISIBLE window, on the synthetic embryo time-lapse
(embryo_timelapse_demo.zarr: 12 timepoints, 15 min apart;
make_demo_embryo_timelapse.py) and the synthetic embryo demo (not a
time-lapse) only.

Usage: python timelapse_0_26_gui_test.py OUT_DIR   (a scratch folder: its outputs are replaced)
Tests the folder in VC_TOOL (default: the tool folder this script is in);
the demos are read from the demo folder next to it (never written).
Checks (the user's layout of 2026-12-14):
- no Time-lapse part and no t row in Ranges;
- the Autocropper's Timepoints searched: greyed out until the group is
  ticked, then 1 to 12, every 1; "here" takes the timepoint shown;
- Every 3: Fit with no region selected searches 4 timepoints and makes a
  moving region; the region's own time range stays all 12;
- the crop window: its Timepoints box starts at the Autocropper's First
  and Last, every 1 (12 timepoints in the list); Every 2: 6; its Crop
  makes an OME-Zarr with 6 timepoints, 30 min apart, that passes the
  tool's own check (timepoint 11 lies after the last one searched, 10);
- on an image that is not a time-lapse: Timepoints searched greyed out,
  and the crop window has no Timepoints box.
Saves autocropper_timepoints.png and crop_window_timepoints.png. Own
settings file in OUT_DIR.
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
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
# A settings file of its own (fresh each run), so that the check never
# reads or changes the user's own settings; set before the tool is imported.
(OUT / "settings.json").unlink(missing_ok=True)
os.environ["VOLUME_CROPPER_SETTINGS"] = str(OUT / "settings.json")
from qtpy.QtCore import Qt  # noqa: E402
from qtpy.QtWidgets import QApplication  # noqa: E402

from volume_cropper import core as vc  # noqa: E402
from volume_cropper import crop_gui  # noqa: E402
from volume_cropper import load_dialog  # noqa: E402
from volume_cropper.crop_window import ZARR, CropWindow  # noqa: E402

DEMOS = TOOL.parent / "volume_cropper_demo_data"
LAPSE = DEMOS / "embryo_timelapse_demo.zarr"
STILL = DEMOS / "embryo_tissue_demo.zarr"
CROPS = OUT / "crops"
shutil.rmtree(CROPS, ignore_errors=True)
results, messages = [], []


def pump(s):
    end = time.time() + s
    while time.time() < end:
        QApplication.instance().processEvents()
        time.sleep(0.02)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}", flush=True)


def wait_for_crop(timeout=180):
    end = time.time() + timeout
    pump(0.5)
    while time.time() < end and w._busy:
        pump(0.2)
    pump(0.5)
    return not w._busy


crop_gui.QMessageBox.warning = staticmethod(
    lambda *a, **k: messages.append(a[:3]))
crop_gui.QMessageBox.critical = staticmethod(
    lambda *a, **k: messages.append(a[:3]))
crop_gui._confirm = lambda *a: True
load_dialog.LoadDialog.exec = lambda self: 1     # "What to load": accepted

for demo in (LAPSE, STILL):
    if not demo.exists():
        print(f"FAIL a demo is missing: {demo}", flush=True)
        sys.exit(1)
viewer, w = crop_gui.open_window(show=True)
window = viewer.window._qt_window
area = QApplication.primaryScreen().availableGeometry()
window.resize(min(1600, area.width() - 40), min(1000, area.height() - 80))
window.move(area.topLeft())
window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
window.show()
w._may_discard_boxes = lambda action: True
pump(2)
w.open_image(LAPSE)
pump(5)
w.path_edit.setText(LAPSE.name)                 # no local path in pictures

check("no Time-lapse part, no t row in Ranges",
      "timelapse" not in w.sections and "t" not in w.range_spins)
w.sections["view"].set_open(False)
w.sections["find"].set_open(True)
group = w.object_group
times = group.timepoints
check("Timepoints searched: greyed out while the Autocropper is off",
      not times.isEnabled())
group.setChecked(True)
group.margin_spin.setValue(10.0)
pump(0.5)
check("ticked: usable, 1 to 12, every 1",
      times.isEnabled() and times.values() == (1, 12, 1)
      and times.summary() == "12 timepoints: 0 to 165 min, every 15 min.",
      f"{times.values()} {times.summary()!r}")
w.ortho._set_cursor({"t": 60.0})                 # timepoint 5
pump(1)
here = [b for b in times.findChildren(type(times.all_button))
        if b.text() == "here"]
here[0].click()
pump(0.3)
check("'here' sets First to the timepoint shown (5)",
      times.values()[0] == 5, str(times.values()))
times.all_timepoints()
times.every_spin.setValue(3)
pump(0.3)
check("Every 3: 4 timepoints (1, 4, 7, 10)",
      times.summary() == "4 timepoints: 0 to 135 min, every 45 min.",
      times.summary())

w._refresh(select=None)
group.fit()                                      # nothing selected
pump(1)
i = len(w.boxes) - 1
box = w.boxes[i] if w.boxes else None
check("Fit with no region: searches 4 timepoints, a moving region",
      box is not None and box.track
      and "of 4 timepoint(s) searched (every 3)" in group.info.text(),
      group.info.text())
check("the region's own time range: all 12 timepoints, every 1",
      box is not None and box.t_step == 1
      and w._t_numbers("t", *box.ranges["t"]) == (1, 12),
      str(box.ranges.get("t") if box else None))
w._refresh(select=i)
pump(1)
window.grab().save(str(OUT / "autocropper_timepoints.png"))

dialog = CropWindow(w, w.crop_request(ZARR, regions=[i]), ())
dialog.show()
pump(1)
check("the crop window: Timepoints 1 to 12, every 1; 12 in the list",
      dialog.timepoints is not None
      and dialog.timepoints.values() == (1, 12, 1)
      and ", 12 timepoints" in dialog.region_list.item(0).text(),
      dialog.region_list.item(0).text())
dialog.timepoints.every_spin.setValue(2)
pump(0.5)
check("Every 2: 6 timepoints in the list and the request",
      ", 6 timepoints" in dialog.region_list.item(0).text()
      and dialog.request().timepoints == (1, 12, 2),
      dialog.region_list.item(0).text())
dialog.grab().save(str(OUT / "crop_window_timepoints.png"))
dialog.folder_edit.setText(str(CROPS))
dialog._crop()
ok = wait_for_crop()
out = vc.output_path_for(w.image, box, CROPS)
crop = vc.open_image(out) if out.exists() else None
shape = crop.levels[0].array.shape if crop is not None else None
interval = crop.levels[0].scale[0] if crop is not None else None
check("the crop: 6 timepoints, 30 min apart, checked OK",
      ok and bool(w.last_results)
      and not any(r.problems for r in w.last_results)
      and shape is not None and shape[0] == 6 and interval == 30.0,
      f"{shape} {interval}")
check("the region itself is unchanged (every 1)", box.t_step == 1)

w.open_image(STILL)
pump(5)
w.path_edit.setText(STILL.name)
check("not a time-lapse: Timepoints searched greyed out",
      not times.isEnabled() and not times.is_time_lapse())
w._new_box({})
w._refresh(select=0)
dialog = CropWindow(w, w.crop_request(ZARR), ())
check("not a time-lapse: no Timepoints box in the crop window",
      dialog.timepoints is None and w.crop_request(ZARR).timepoints is None)
dialog.reject()
dialog.deleteLater()

check("no messages", not messages, str([m[1:] for m in messages]))
print(f"{sum(results)}/{len(results)} checks passed", flush=True)
viewer.close()
pump(0.5)
sys.exit(0 if all(results) else 1)
