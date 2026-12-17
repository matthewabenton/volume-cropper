"""0.26.1 Does napari's cache count the same memory more than once?
In a VISIBLE window, on the synthetic embryo demo only
(embryo_tissue_demo.zarr, read, never written).

Usage: python cache_count_0_26_1_check.py OUT_DIR [--3d]
    (OUT_DIR: a scratch folder; its settings.json and result.txt are
    replaced; --3d opens the image with the 3D view on)
Tests the folder in VC_TOOL (default: the tool folder this script is in).

Opens the demo, moves through z, y and x so that the views read data,
then compares:

- what the cache says it holds (cachey's total_bytes, which the memory
  line showed in GB until 0.26.0), with
- the memory its entries really keep: each numpy array is followed
  through .base to the buffer it was cut from, and every buffer is
  counted once.

Result on 2026-12-15 (napari 0.9.2, Windows): 136.0 MB counted for
43.5 MB of distinct buffers after opening, 312.2 MB for 119.5 MB after
moving (2.6 to 3.1 times): the "getitem" and "transpose" entries are
views of the "from-zarr" chunks. So 0.26.1's memory line shows how full
the cache is, not GB.
Own settings file in OUT_DIR.
"""
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

TOOL = Path(os.environ.get(
    "VC_TOOL", str(Path(__file__).resolve().parents[1])))
sys.path.insert(0, str(TOOL))
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
SHOW_3D = "--3d" in sys.argv
# A settings file of its own (fresh each run): the user's own settings
# are neither read nor changed; set before the tool is imported.
(OUT / "settings.json").unlink(missing_ok=True)
os.environ["VOLUME_CROPPER_SETTINGS"] = str(OUT / "settings.json")

import numpy as np  # noqa: E402
from qtpy.QtWidgets import QApplication  # noqa: E402

from volume_cropper import crop_gui, load_dialog, memory_bar  # noqa: E402
from volume_cropper import core as vc  # noqa: E402

DEMO = TOOL.parent / "volume_cropper_demo_data" / "embryo_tissue_demo.zarr"


def pump(seconds):
    """Let Qt (and napari's slicing) run for a while."""
    end = time.time() + seconds
    while time.time() < end:
        QApplication.instance().processEvents()
        time.sleep(0.02)


def owner(value):
    """The object that really owns an array's memory: follow .base from a
    view to the array (or other buffer, e.g. bytes) it was cut from."""
    while isinstance(value, np.ndarray) and value.base is not None:
        value = value.base
    return value


def size_of(buffer):
    """Bytes of a buffer: an array's nbytes, else its memoryview's."""
    if isinstance(buffer, np.ndarray):
        return buffer.nbytes
    try:
        return memoryview(buffer).nbytes
    except TypeError:
        return 0


def report(label):
    """Print (and add to result.txt) the cache's count against the
    distinct memory its entries keep."""
    cache = memory_bar.napari_cache()
    owners, by_kind, views = {}, defaultdict(int), 0
    kinds = Counter()
    for key, value in list(cache.data.items()):
        name = key[0] if isinstance(key, tuple) else key
        kind = str(name).rsplit("-", 1)[0]     # the dask task's name
        kinds[kind] += 1
        if isinstance(value, np.ndarray):
            by_kind[kind] += value.nbytes
            if value.base is not None:
                views += 1
            buffer = owner(value)
            owners[id(buffer)] = size_of(buffer)
    lines = [
        f"--- {label}",
        f"cache entries: {len(cache.data)}, of them views of other "
        f"memory: {views}",
        f"cache says it holds:          {vc.format_bytes(cache.total_bytes)}",
        f"distinct memory it keeps:     "
        f"{vc.format_bytes(sum(owners.values()))} ({len(owners)} buffers)",
        f"program's memory (rss):       "
        f"{vc.format_bytes(memory_bar.process_bytes() or 0)}",
        "entries by task kind (count, bytes counted):",
    ]
    for kind, n in kinds.most_common():
        lines.append(f"  {kind}: {n}, {vc.format_bytes(by_kind[kind])}")
    text = "\n".join(lines)
    print(text, flush=True)
    with open(OUT / "result.txt", "a", encoding="utf-8") as f:
        f.write(text + "\n")


load_dialog.LoadDialog.exec = lambda self: 1     # "What to load": accepted
(OUT / "result.txt").unlink(missing_ok=True)
viewer, w = crop_gui.open_window(show=True)
pump(2)
w.open_image(str(DEMO), choice=load_dialog.LoadChoice(show_3d=SHOW_3D))
pump(4)
report("after opening" + (" (3D view on)" if SHOW_3D else ""))

# Move through the image as a person would: z in XY, then y and x.
dims = viewer.dims
for axis in range(dims.ndim - 3, dims.ndim):
    n = int(dims.nsteps[axis])
    for step in range(0, n, max(1, n // 25)):
        dims.set_current_step(axis, step)
        pump(0.15)
pump(2)
report("after moving through z, y and x")

viewer.close()
pump(1)
