"""The crop windows (0.24.0, the user's wish: item 10 of the feedback of
2026-12-03).

The Output part has two buttons, "Crop and save as OME-Zarr…" and "Crop
and save as TIFF…"; each opens one of these windows, with:

- the output folder (with Browse…);
- the channels, all ticked at first: the same channels for every region
  of the run (until 0.23 each region kept its own; the library, the
  notebook and the command line still do);
- (0.26.0, the user's layout of 2026-12-14) for a time-lapse, the
  timepoints: First, Last and Every, likewise the same for every region of
  the run (until then each region kept its own, set in the panel), at
  first the Autocropper's First and Last, every one;
- the crop regions, one tick each with its size, Select all / Select
  none; the TIFF window also lists the whole image (the part loaded),
  ticked when there is no region (item 6);
- for a TIFF: its resolution (with the voxel size) and Compress (zstd);
- Overwrite earlier crops (always unticked at first: safer);
- the total size, and Crop / Close.

The window only gathers the choices into a CropRequest. The panel
(crop_gui.CropWidget) plans the crops (crop_items), checks them and starts
them (start_crop) as before; a problem is shown in a message over this
window, which then stays open. Scripts and tests can skip the window:
panel.start_crop(panel.crop_request(TIFF, regions=[0])).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from qtpy.QtCore import Qt
from qtpy.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog,
                            QGroupBox, QHBoxLayout, QLineEdit, QListWidget,
                            QListWidgetItem, QPushButton, QVBoxLayout)

from volume_cropper import core as vc
from volume_cropper import timepoints as tp
# (0.23.0) plain-text labels; names from files are shown as they are
from volume_cropper.qt_text import QLabel

ZARR, TIFF = "zarr", "tiff"
# The "Whole image" entry's number in a window's list of crops.
WHOLE = -1


@dataclass
class CropRequest:
    """What one crop run makes.

    kind: ZARR (an OME-Zarr crop of each region) or TIFF (a TIFF of each).
    out_dir: the output folder ("" = ask when Crop is pressed).
    regions: the numbers of the regions in the panel's list.
    whole: (TIFF only) also the whole image, as far as it is loaded.
    channels: the channels kept, None = all.
    overwrite: replace earlier crops of the same names.
    tiff_level: the level a TIFF is saved at (0 = full resolution); None
        for an image file read into memory, whose crop is itself the TIFF.
    compress: zstd for the TIFFs.
    timepoints: (0.26.0) (first, last, every) for every crop of the run,
        timepoint numbers (1 = the image's first); None = each region's
        own (and for an image that is not a time-lapse).
    """

    kind: str
    out_dir: str = ""
    regions: list[int] = field(default_factory=list)
    whole: bool = False
    channels: list[int] | None = None
    overwrite: bool = False
    tiff_level: int | None = 0
    compress: bool = False
    timepoints: tuple[int, int, int] | None = None


@dataclass
class CropItem:
    """One crop of a request, as the panel plans it (crop_items).

    index: the region's number in the list, or WHOLE.
    name: what the list shows (the region's name, or "Whole image").
    box: a copy of the region, with the run's channels.
    plan: its vc.CropPlan, or None if it cannot be cropped (problem).
    size: the bytes it writes (uncompressed).
    voxels: its size in voxels, e.g. "40 × 120 × 96 voxels".
    """

    index: int
    name: str
    box: vc.CropBox
    plan: object = None
    size: int = 0
    voxels: str = ""
    problem: str = ""


class CropWindow(QDialog):
    """"Crop and save as OME-Zarr" or "Crop and save as TIFF" (see the
    module docstring). panel: the CropWidget (it plans and starts the
    crops). request: the starting choices (CropWidget.crop_request).
    levels: for a TIFF of an OME-Zarr, the resolution list's (text, level)
    items."""

    def __init__(self, panel, request: CropRequest, levels=(), parent=None):
        super().__init__(parent if parent is not None else panel)
        self.panel = panel
        self.kind = request.kind
        image = panel.image
        tiff = request.kind == TIFF
        self.setWindowTitle("Crop and save as TIFF" if tiff
                            else "Crop and save as OME-Zarr")
        layout = QVBoxLayout(self)

        row = QHBoxLayout()
        row.addWidget(QLabel("Output folder"))
        self.folder_edit = QLineEdit(request.out_dir)
        self.folder_edit.setPlaceholderText("asked when you press Crop")
        self.folder_edit.setMinimumWidth(320)
        row.addWidget(self.folder_edit, 1)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        row.addWidget(browse)
        layout.addLayout(row)

        self.channel_checks: list[QCheckBox] = []
        if image.channel_axis is not None:
            group = QGroupBox("Channels")
            row = QHBoxLayout(group)
            for k, label in enumerate(image.channel_labels):
                # (a check box shows plain text; "&" would mark a key)
                check = QCheckBox(f"{k}: {label}".replace("&", "&&"))
                check.setChecked(request.channels is None
                                 or k in request.channels)
                check.toggled.connect(lambda _: self._refresh_items())
                row.addWidget(check)
                self.channel_checks.append(check)
            row.addStretch()
            layout.addWidget(group)

        # (0.26.0) the timepoints every crop of the run keeps
        self.timepoints = None
        axis = panel._time_axis()
        if axis is not None and tp.frames(image, axis)[2] > 1:
            group = QGroupBox("Timepoints")
            inner = QVBoxLayout(group)
            self.timepoints = tp.TimepointsBox("kept")
            self.timepoints.set_image(image, axis, request.timepoints)
            self.timepoints.changed.connect(self._refresh_items)
            inner.addWidget(self.timepoints)
            layout.addWidget(group)

        group = QGroupBox("Crop regions")
        inner = QVBoxLayout(group)
        self.region_list = QListWidget()
        self.region_list.itemChanged.connect(lambda _: self._update_total())
        inner.addWidget(self.region_list)
        row = QHBoxLayout()
        for text, ticked in (("Select all", True), ("Select none", False)):
            button = QPushButton(text)
            button.clicked.connect(
                lambda _=False, ticked=ticked: self._tick_all(ticked))
            row.addWidget(button)
        row.addStretch()
        inner.addLayout(row)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setVisible(False)
        inner.addWidget(self.note)
        layout.addWidget(group)

        self.level_combo = None
        self.compress_check = None
        if tiff:
            if levels:            # an OME-Zarr: its pyramid levels
                row = QHBoxLayout()
                row.addWidget(QLabel("Resolution"))
                self.level_combo = QComboBox()
                for text, level in levels:
                    self.level_combo.addItem(text, level)
                self.level_combo.setCurrentIndex(
                    max(self.level_combo.findData(request.tiff_level), 0))
                self.level_combo.setToolTip(
                    "Full resolution or a coarser pyramid level, with its "
                    "voxel size (z × y × x).")
                self.level_combo.currentIndexChanged.connect(
                    lambda _: self._refresh_items())
                row.addWidget(self.level_combo, 1)
                layout.addLayout(row)
            self.compress_check = QCheckBox("Compress (zstd)")
            self.compress_check.setChecked(request.compress)
            self.compress_check.setToolTip(
                "Lossless: TIFFs about half the size, but slower to open "
                "(Fiji opens them through Bio-Formats).")
            layout.addWidget(self.compress_check)
        self.overwrite_check = QCheckBox("Overwrite earlier crops")
        self.overwrite_check.setChecked(request.overwrite)
        self.overwrite_check.setToolTip(
            "Replace earlier crops of the same names (only crops made by "
            "this tool).")
        layout.addWidget(self.overwrite_check)
        self.total_label = QLabel("")
        layout.addWidget(self.total_label)

        row = QHBoxLayout()
        row.addStretch()
        self.crop_button = QPushButton("Crop")
        self.crop_button.setDefault(True)
        self.crop_button.clicked.connect(self._crop)
        row.addWidget(self.crop_button)
        close = QPushButton("Close")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        layout.addLayout(row)

        self.items: list[CropItem] = []
        self._ticked = set(request.regions) | ({WHOLE} if request.whole
                                               else set())
        self._refresh_items()

    # --- the choices ----------------------------------------------------------

    def channels(self) -> list[int] | None:
        """The channels ticked (None = all, also for an image without a
        channel axis)."""
        if not self.channel_checks:
            return None
        ticked = [k for k, check in enumerate(self.channel_checks)
                  if check.isChecked()]
        return None if len(ticked) == len(self.channel_checks) else ticked

    def ticked(self) -> list[int]:
        """The numbers of the crops ticked (regions; WHOLE)."""
        return [self.items[row].index for row in range(self.region_list.count())
                if self.region_list.item(row).checkState()
                == Qt.CheckState.Checked]

    def request(self) -> CropRequest:
        ticked = self.ticked()
        return CropRequest(
            kind=self.kind, out_dir=self.folder_edit.text().strip(),
            regions=[i for i in ticked if i != WHOLE],
            whole=WHOLE in ticked, channels=self.channels(),
            overwrite=self.overwrite_check.isChecked(),
            tiff_level=(self.level_combo.currentData()
                        if self.level_combo is not None
                        else None if self.panel.image.in_memory else 0),
            compress=(self.compress_check is not None
                      and self.compress_check.isChecked()),
            timepoints=(self.timepoints.values()
                        if self.timepoints is not None else None))

    # --- the list and the total -----------------------------------------------

    def _refresh_items(self):
        """Plan every crop the window offers again (the channels, the
        timepoints or the resolution changed), keeping what is ticked."""
        if self.region_list.count():
            self._ticked = set(self.ticked())
        everything = self.request()
        everything.regions = list(range(len(self.panel.boxes)))
        everything.whole = self.kind == TIFF
        self.items = self.panel.crop_items(everything)
        self.region_list.blockSignals(True)
        self.region_list.clear()
        for item in self.items:
            if item.plan is None:
                text = f"{item.name}: cannot be cropped: {item.problem}"
            else:
                text = (f"{item.name}: {item.voxels}, "
                        f"{vc.format_bytes(item.size)}")
            row = QListWidgetItem(text)
            flags = Qt.ItemFlag.ItemIsUserCheckable
            if item.plan is not None:
                flags |= Qt.ItemFlag.ItemIsEnabled
            row.setFlags(flags)
            row.setCheckState(
                Qt.CheckState.Checked
                if item.plan is not None and item.index in self._ticked
                else Qt.CheckState.Unchecked)
            self.region_list.addItem(row)
        self.region_list.blockSignals(False)
        self._fit_list()
        # (0.23.6's message, now here) nothing to crop yet
        empty = not self.panel.boxes and self.kind == ZARR
        self.note.setText("No crop regions yet: draw one first (New region "
                          "in Crop regions)." if empty else "")
        self.note.setVisible(empty)
        self._update_total()

    def _fit_list(self):
        """The list as tall as its rows, as the panel's region list: 2 rows
        at least, 10 at most (then it scrolls)."""
        rows = max(2, min(self.region_list.count(), 10))
        row_height = self.region_list.sizeHintForRow(0)
        if row_height <= 0:
            row_height = self.region_list.fontMetrics().height() + 6
        frame = 2 * self.region_list.frameWidth()
        self.region_list.setFixedHeight(rows * row_height + frame + 2)

    def _tick_all(self, ticked: bool):
        state = Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked
        self.region_list.blockSignals(True)
        for row in range(self.region_list.count()):
            item = self.region_list.item(row)
            if item.flags() & Qt.ItemFlag.ItemIsEnabled:
                item.setCheckState(state)
        self.region_list.blockSignals(False)
        self._update_total()

    def _update_total(self):
        ticked = set(self.ticked())
        chosen = [item for item in self.items if item.index in ticked]
        total = sum(item.size for item in chosen)
        what = "TIFF" if self.kind == TIFF else "crop"
        n = len(chosen)
        self.total_label.setText(
            f"{n} {what}{'s' * (n != 1)}, {vc.format_bytes(total)} "
            "(uncompressed)" if n else f"No {what} ticked.")
        no_channel = bool(self.channel_checks) and not any(
            check.isChecked() for check in self.channel_checks)
        self.crop_button.setEnabled(bool(n) and not no_channel)
        if no_channel:
            self.total_label.setText("Tick at least one channel.")

    # --- buttons ------------------------------------------------------------------

    def _browse(self):
        path = QFileDialog.getExistingDirectory(
            self, "Folder for the crops", self.folder_edit.text().strip())
        if path:
            self.folder_edit.setText(path)

    def _crop(self):
        """Check and start the crops (the panel does both); the window
        closes once they have started, the Output part shows the progress."""
        if not self.folder_edit.text().strip():
            self._browse()
            if not self.folder_edit.text().strip():
                return
        if self.panel.start_crop(self.request(), parent=self):
            self.accept()
