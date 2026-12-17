"""(0.25.0, the user's wish of 2026-12-10) The memory line under the side
panel, like the memory figure in Fiji's status bar.

Every REFRESH_MS it shows, on one line, e.g. "Memory used: 5.7 GB (cache
40 % full)":

- how much memory this program uses (all its windows together): the
  "working set" that psutil calls rss, about what Windows' Task Manager
  shows for it;
- how full napari's cache of image data already read is, as a share of
  its size (napari's own setting, also in Settings, tab Window).

(0.26.1, the user's wishes of 2026-12-15) Until 0.26.0 the line showed
the cache in GB ("cache 8.5 GB of 8.5 GB") and, on a second line, the
computer's free memory. The second line is gone (not needed). The cache
is now a share because napari's byte count is not memory: it adds up the
size of every piece it keeps, and many pieces are views of others (a
block read from the file, then the channel cut out of it, then that with
its axes reordered for a view: dask tasks "from-zarr", "getitem",
"transpose"), so the same memory is counted 2 to 3 times. Measured on
the embryo demo in the window (dev/cache_count_0_26_1_check.py,
2026-12-15): 312 MB counted, 120 MB of distinct buffers; the user saw the
cache's GB figure above "Memory used", and the program's private memory
was below it too. napari applies its size limit to the same count, so
the share is right.

*Free memory* (like a click on Fiji's status bar) empties napari's cache
and runs Python's garbage collection, which deletes objects that nothing
uses any more. For NOTE_S seconds the line then says how much the program
has given back since the click (napari lets go of some data a moment
later). That is often less than the cache seemed to hold: much of the
cache is the same data the views still show (e.g. the 3D view's volume),
which stays in memory. Measured on the demo embryo (3 channels, 3D at
level 0, 2026-12-10): cache 1.3 GB (napari's count); Free memory gave back
0.3 GB with the 3D view on, 0.9 GB (1.7 to 0.8 GB) with it switched off
first. Anything needed again is read again from the image's files.

The line is outside the panel's scroll area (attach_panel puts it there),
so it stays in sight however far the panel is scrolled.

(0.26.1, the user's wish of 2026-12-16) The line has a background of its
own, napari's lighter panel colour (the theme's "foreground", #414851 in
the dark theme, also the colour of the window's draggable borders), so
that it reads as a separate strip that always stays, not as the last line
of the panel. Same place and height as before. Mock-ups of other places
(the status bar, the top of the panel, a titled panel) and a filling bar
for the cache were not chosen.
"""
import gc
import time

from qtpy.QtCore import Qt, QTimer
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
STRIP_COLOR = "#414851"   # the dark theme's "foreground", if none is known


def strip_color(viewer) -> str:
    """(0.26.1) The background of the memory line: the "foreground" colour
    of the window's napari theme (lighter than the panel in the dark
    theme, darker in the light one)."""
    try:
        from napari.utils.theme import get_theme
        return get_theme(viewer.theme).foreground.as_hex()
    except Exception:
        return STRIP_COLOR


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


def cache_fill() -> str:
    """(0.26.1) How full napari's cache is, in words: "off", "empty",
    "40 % full" or "full". A share of its size, not bytes: napari's byte
    count holds the same memory several times (see the module's
    docstring), and its size limit applies to that count."""
    if not cache_enabled():
        return "off"
    cache = napari_cache()
    size = cache.available_bytes
    if cache.total_bytes <= 0 or size <= 0:
        return "empty"
    share = cache.total_bytes / size
    if share >= 0.995:               # would round to 100 %
        return "full"
    # at least "1 %" while anything is held, so "empty" means empty
    return f"{max(1, round(share * 100))} % full"


def used_text(note: str | None = None) -> str:
    """The line, e.g. "Memory used: 3.2 GB (cache 40 % full)"; with a
    note (after Free memory), the note in place of the cache's share."""
    used = process_bytes()
    text = "Memory used: " + (vc.format_bytes(used) if used is not None
                              else "unknown")
    if note is None:
        fill = cache_fill()
        note = "cache off" if fill == "off" else f"cache {fill}"
    return f"{text} ({note})"


class MemoryBar(QWidget):
    """The memory line and its *Free memory* button (see the module's
    docstring). Its timer is its child, so it stops when the window is
    closed and the bar deleted. background: the strip's colour (0.26.1;
    None = the panel's own)."""

    def __init__(self, parent: QWidget | None = None,
                 background: str | None = None):
        super().__init__(parent)
        if background is not None:
            # A plain QWidget paints no style-sheet background unless asked
            # to. The "#memoryBar" selector colours this widget only, not
            # the label and button inside it (they keep napari's style).
            self.setObjectName("memoryBar")
            self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            self.setStyleSheet(f"#memoryBar {{ background: {background}; }}")
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 2, 6, 2)
        self.label = QLabel()
        self.label.setToolTip(
            "Memory used by this program (all its windows), and how full "
            "the cache of image data already read is. Its size: Settings, "
            "tab Window.")
        row.addWidget(self.label, 1)
        self.free_button = QPushButton("Free memory")
        self.free_button.setToolTip(
            "Empty the cache and free memory no longer in use; what the "
            "views show stays. Data needed again are read again from the "
            "files.")
        self.free_button.clicked.connect(self.free_memory)
        row.addWidget(self.free_button)
        # After Free memory, "freed ..." replaces the cache's share until
        # _note_until; _before = the memory used just before the click
        self._before, self._note_until = None, 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(REFRESH_MS)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def refresh(self):
        """Read the numbers again and show them."""
        note = None
        if time.monotonic() < self._note_until:
            freed = self.freed()
            note = ("memory freed" if freed is None else
                    f"freed {vc.format_bytes(freed)}")
        self.label.setText(used_text(note))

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
