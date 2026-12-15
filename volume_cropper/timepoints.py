"""Timepoints of a time-lapse (0.26.0, the user's layout of 2026-12-14).

First, Last and Every, as numbers 1, 2, 3 ... (like Fiji's frames), each
with its time beside it, an "All timepoints" button, and a line below that
says what they give, e.g. "58 timepoints: 40 to 950 min, every 20 min."

The widget is used twice:
- in the Autocropper: the timepoints a fit searches (Fit region to
  object, Fit all regions, Fit to seeds);
- in the crop windows: the timepoints every region of a crop run keeps
  (like the windows' Channels: the same for all regions; the library, the
  notebook and the command line keep each region's own).

Regions keep times, not numbers (as the boxes file): time_range() gives the
times of the first and last timepoint (frame centres), as box.ranges holds
them.
"""

from __future__ import annotations

from qtpy.QtCore import Qt, Signal
from qtpy.QtWidgets import QGridLayout, QPushButton, QSpinBox, QWidget

from volume_cropper import core as vc
# plain-text labels (see qt_text)
from volume_cropper.qt_text import QLabel


def frames(image: vc.OmeZarrImage, axis: str) -> tuple[float, float, int]:
    """The time axis at level 0: (time of the first timepoint, interval
    between timepoints, number of timepoints)."""
    i = image.axis_names.index(axis)
    level0 = image.levels[0]
    return (level0.translation[i], level0.scale[i], level0.array.shape[i])


def time_of(image: vc.OmeZarrImage, axis: str, number: int) -> float:
    """The time of timepoint `number` (1 = the first)."""
    first, interval, _ = frames(image, axis)
    return first + (number - 1) * interval


def numbers(image: vc.OmeZarrImage, axis: str, low: float,
            high: float) -> tuple[int, int]:
    """The first and last timepoint (1 = the first) of a time range: all
    timepoints it touches, as a crop counts them."""
    first, interval, n = frames(image, axis)
    start, end = vc.physical_to_index_range(min(low, high), max(low, high),
                                            interval, first)
    start, end = min(max(start, 0), n - 1), min(max(end, 1), n)
    return start + 1, max(end, start + 1)


def unit_of(image: vc.OmeZarrImage, axis: str) -> str:
    """The time unit as the window shows it, e.g. "min"."""
    return vc.short_unit(image.unit(axis))


def summary(image: vc.OmeZarrImage, axis: str, first: int, last: int,
            every: int) -> str:
    """What timepoints first to last, every n-th, give: "58 timepoints: 40
    to 950 min, every 20 min." (the last one taken, not `last`, ends it)."""
    first, last = sorted((first, last))
    every = max(int(every), 1)
    count = len(range(first, last + 1, every))
    end = first + (count - 1) * every
    _, interval, _ = frames(image, axis)
    unit = unit_of(image, axis)
    text = (f"{count} timepoint{'s' * (count != 1)}: "
            f"{time_of(image, axis, first):g}")
    if count > 1:
        text += (f" to {time_of(image, axis, end):g} {unit}, every "
                 f"{every * interval:g} {unit}")
    else:
        text += f" {unit}"
    return text.replace(" ,", ",") + "."


class TimepointsBox(QWidget):
    """First, Last, Every and All timepoints, with the summary line below.

    what: what the timepoints are for, in the tooltips ("searched",
        "kept").
    here: (optional) a function giving the number of the timepoint shown
        in the views; then First and Last get "here" buttons.
    changed: emitted when the timepoints change (not by set_values).
    """

    changed = Signal()

    def __init__(self, what: str, here=None, parent=None):
        super().__init__(parent)
        self.image, self.axis, self._here = None, None, here
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        self.first_spin, self.last_spin = QSpinBox(), QSpinBox()
        for row, (text, spin) in enumerate((("First", self.first_spin),
                                            ("Last", self.last_spin))):
            grid.addWidget(QLabel(text), row, 0)
            spin.setKeyboardTracking(False)      # update when typing ends
            spin.setToolTip(f"The {text.lower()} timepoint {what} (1 = the "
                            "image's first, as Fiji's frames), with its time.")
            spin.valueChanged.connect(self._changed)
            grid.addWidget(spin, row, 1)
            if here is not None:
                button = QPushButton("here")
                button.setToolTip(f"Set the {text.lower()} timepoint to the "
                                  "one shown")
                button.setMaximumWidth(48)
                button.clicked.connect(
                    lambda _=False, spin=spin: spin.setValue(self._here()))
                grid.addWidget(button, row, 2, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(QLabel("Every"), 2, 0)
        self.every_spin = QSpinBox()
        self.every_spin.setKeyboardTracking(False)
        self.every_spin.setToolTip(f"Every n-th timepoint {what}, from the "
                                   "first (1 = all).")
        self.every_spin.valueChanged.connect(self._changed)
        grid.addWidget(self.every_spin, 2, 1)
        self.all_button = QPushButton("All timepoints")
        self.all_button.setToolTip("The image's first to last timepoint, "
                                   "every one.")
        self.all_button.clicked.connect(self.all_timepoints)
        grid.addWidget(self.all_button, 2, 2)
        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        grid.addWidget(self.summary_label, 3, 0, 1, 3)
        grid.setColumnStretch(1, 1)

    # --- the image ------------------------------------------------------------

    def set_image(self, image, axis: str | None, values=None):
        """Show the timepoints of `axis` of `image` (None: no time-lapse,
        the fields greyed out), set to `values` (first, last, every;
        default all timepoints)."""
        self.image, self.axis = image, axis
        n = frames(image, axis)[2] if axis is not None else 1
        for spin in (self.first_spin, self.last_spin, self.every_spin):
            spin.blockSignals(True)
            spin.setRange(1, max(n, 1))
            spin.blockSignals(False)
        self.set_values(*(values or (1, n, 1)))

    def is_time_lapse(self) -> bool:
        """Whether there are timepoints to choose (more than one)."""
        return self.axis is not None and frames(self.image, self.axis)[2] > 1

    def set_usable(self, on: bool):
        """Usable if `on` and there is a time-lapse; greyed out otherwise.
        (A new name rather than Qt's setEnabled: Qt calls its own version
        directly at times, which would skip a Python one.)"""
        self.setEnabled(bool(on) and self.is_time_lapse())

    # --- the values -------------------------------------------------------------

    def values(self) -> tuple[int, int, int]:
        """(first, last, every): first <= last, whichever field holds
        which."""
        first, last = sorted((self.first_spin.value(), self.last_spin.value()))
        return first, last, self.every_spin.value()

    def set_values(self, first: int, last: int, every: int = 1):
        for spin, value in ((self.first_spin, first), (self.last_spin, last),
                            (self.every_spin, every)):
            spin.blockSignals(True)
            spin.setValue(int(value))
            spin.blockSignals(False)
        self._show()

    def all_timepoints(self):
        """The image's first to last timepoint, every one."""
        if self.axis is not None:
            self.set_values(1, self.first_spin.maximum(), 1)
            self.changed.emit()

    def time_range(self) -> tuple[float, float] | None:
        """The times of the first and last timepoint (frame centres), as a
        region's range along t; None without a time-lapse."""
        if self.axis is None:
            return None
        first, last, _ = self.values()
        return (time_of(self.image, self.axis, first),
                time_of(self.image, self.axis, last))

    def summary(self) -> str:
        if self.axis is None:
            return ""
        return summary(self.image, self.axis, *self.values())

    # --- inside -------------------------------------------------------------------

    def _changed(self, *_):
        self._show()
        self.changed.emit()

    def _show(self):
        """Each number's time beside it, and the summary line."""
        if self.axis is None:
            for spin in (self.first_spin, self.last_spin):
                spin.setSuffix("")
            self.summary_label.setText("")
            return
        unit = unit_of(self.image, self.axis)
        for spin in (self.first_spin, self.last_spin):
            time = time_of(self.image, self.axis, spin.value())
            spin.setSuffix(f"  ({time:g} {unit})".replace(" )", ")"))
        self.summary_label.setText(self.summary())
