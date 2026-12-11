"""(0.25.0, the user's wish of 2026-12-10) The memory line under the side
panel, like the memory figure in Fiji's status bar.

Every REFRESH_MS it shows:

- how much memory this program uses (all its windows together): the
  "working set" that psutil calls rss, about what Windows' Task Manager
  shows for it;
- how much of that is napari's cache of image data already read, and the
  cache's size (napari's own setting, also in Settings, tab Window);
- how much memory the computer still has free, for all programs.

*Free memory* (like a click on Fiji's status bar) empties napari's cache
and runs Python's garbage collection, which deletes objects that nothing
uses any more. For NOTE_S seconds the line then says how much the program
has given back since the click (napari lets go of some data a moment
later). That is often less than the cache held: much of the cache is the
same data the views still show (e.g. the 3D view's volume), which stays
in memory. Measured on the demo embryo (3 channels, 3D at level 0,
2026-12-10): cache 1.3 GB; Free memory gave back 0.3 GB with the 3D view
on, 0.9 GB (1.7 to 0.8 GB) with it switched off first. Anything needed
again is read again from the image's files.

The line is outside the panel's scroll area (attach_panel puts it there),
so it stays in sight however far the panel is scrolled.
"""
import gc
import time

from qtpy.QtCore import QTimer
from qtpy.QtWidgets import QHBoxLayout, QPushButton, QWidget

from volume_cropper import core as vc
# labels that show plain text only (see qt_text)
from volume_cropper.qt_text import QLabel

try:                      # napari itself needs psutil, so this is a guard
    import psutil
except ImportError:
    psutil = None

REFRESH_MS = 2000     # how often the numbers are read again
NOTE_S = 6.0          # how long "Freed ..." stays on the line


def napari_cache():
    """napari's cache of image data, shared by all napari windows of this
    program (a cachey.Cache: total_bytes, available_bytes, clear())."""
    from napari.utils import resize_dask_cache
    return resize_dask_cache().cache     # no arguments: only returns it


def cache_enabled() -> bool:
    """Whether napari's cache is switched on (its own setting)."""
    from napari.settings import get_settings
    dask = get_settings().application.dask
    return bool(dask.enabled) and dask.cache > 0


def process_bytes() -> int | None:
    """The memory this program uses now (its working set, psutil's rss),
    or None where that cannot be read."""
    try:
        return int(psutil.Process().memory_info().rss)
    except Exception:
        return None


def used_text() -> str:
    """The first line, e.g. "Memory used: 3.2 GB (cache 2.1 GB of 8.5 GB)"."""
    used = process_bytes()
    text = "Memory used: " + (vc.format_bytes(used) if used is not None
                              else "unknown")
    if cache_enabled():
        cache = napari_cache()
        held = cache.total_bytes          # "0", not "0.0 B", when empty
        held = vc.format_bytes(held) if held >= 1000 else "0"
        text += (f" (cache {held} of "
                 f"{vc.format_bytes(cache.available_bytes)})")
    else:
        text += " (cache off)"
    return text


def computer_text() -> str:
    """The second line, e.g. "Computer: 14.0 GB of 31.7 GB free"."""
    try:
        memory = psutil.virtual_memory()
    except Exception:
        return "Computer: free memory unknown"
    return (f"Computer: {vc.format_bytes(memory.available)} of "
            f"{vc.format_bytes(memory.total)} free")


class MemoryBar(QWidget):
    """The memory line and its *Free memory* button (see the module's
    docstring). Its timer is its child, so it stops when the window is
    closed and the bar deleted."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 2, 6, 2)
        self.label = QLabel()
        self.label.setToolTip(
            "Memory used by this program (all its windows), the part of it "
            "that is the cache of image data, and the computer's free "
            "memory.")
        row.addWidget(self.label, 1)
        self.free_button = QPushButton("Free memory")
        self.free_button.setToolTip(
            "Empty the cache and free memory no longer in use. Data needed "
            "again are read again from the files.")
        self.free_button.clicked.connect(self.free_memory)
        row.addWidget(self.free_button)
        # After Free memory, "Freed ..." replaces the second line until
        # _note_until (so the line keeps its height and the panel above
        # does not jump); _before = the memory used just before the click
        self._before, self._note_until = None, 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(REFRESH_MS)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def refresh(self):
        """Read the numbers again and show them."""
        second = computer_text()
        if time.monotonic() < self._note_until:
            freed = self.freed()
            second = ("Memory freed." if freed is None else
                      f"Freed {vc.format_bytes(freed)} (the views keep what "
                      f"they show).")
        self.label.setText(f"{used_text()}\n{second}")

    def freed(self) -> int | None:
        """Bytes given back since the last Free memory (None if unknown).
        Measured again at each refresh: napari lets go of some data a
        moment after the click."""
        now = process_bytes()
        if self._before is None or now is None:
            return None
        return max(0, self._before - now)

    def free_memory(self) -> int | None:
        """Empty napari's cache and collect Python's garbage; show and
        return how many bytes the program gave back so far (None if
        unknown)."""
        self._before = process_bytes()
        napari_cache().clear()
        gc.collect()
        self._note_until = time.monotonic() + NOTE_S
        self.refresh()
        return self.freed()
