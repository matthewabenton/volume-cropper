"""Tests for the crop windows of 0.24.0 (the user's UI feedback of
2026-12-03, items 6 and 10), in hidden windows.

Run with ``python -m pytest tests/test_crop_windows.py``. They check that:
- the Output part has two buttons: "Crop and save as OME-Zarr…" (greyed
  out for a file read into memory, whose crops are TIFFs) and "Crop and
  save as TIFF…"; both are off without an image and while a crop runs;
- a window starts with the regions selected in the list ticked (all if
  none is), every channel ticked, Overwrite unticked, the folder used last
  in this window or else the one in Settings, and the TIFF resolution and
  compression from Settings (a file read into memory: compressed if the
  file is);
- the TIFF window also lists the whole image, ticked when there is no
  region; the sizes and the total follow the channels and the resolution;
  Crop is off with nothing ticked or no channel;
- Crop in the TIFF window writes one TIFF per ticked crop, at the chosen
  level, with the channels ticked (the same pixels as the source), and
  nothing else; the window closes and the next one starts in that folder;
- an OME-Zarr crop keeps the channels the run asks for in every region
  (the regions' own channels stay as they are);
- the checks before cropping say why nothing happens (no image, no
  region, none ticked, no folder, outputs that exist), over the window.
"""

import tempfile
from pathlib import Path

import numpy as np
import tifffile
from qtpy import sip

from volume_cropper import core as vc
from volume_cropper import settings
from test_settings import _OwnSettings
from test_volume_cropper import make_test_image


def _open(tool_window, qtbot, path):
    from volume_cropper.load_dialog import LoadChoice
    viewer, panel = tool_window()
    panel.open_image(path, choice=LoadChoice())
    qtbot.wait(300)
    return viewer, panel


def _regions(panel, *names):
    """Crop regions of the test image (ranges in µm: z 0-80, y and x
    0-37), selected: none."""
    panel.boxes = [vc.CropBox(name, {"z": (10.0 + 4 * k, 70.0),
                                     "y": (2.0, 30.0 - 2 * k),
                                     "x": (2.0, 30.0)})
                   for k, name in enumerate(names)]
    panel._refresh(select=0)
    panel.box_list.setCurrentRow(-1)
    panel.box_list.clearSelection()


def _window(panel, kind, monkeypatch, opened):
    """The crop window the button opens (its exec does not wait); it is
    added to `opened`, for _close."""
    from volume_cropper import crop_gui
    before = len(opened)
    monkeypatch.setattr(crop_gui.CropWindow, "exec",
                        lambda self: opened.append(self) or 0)
    panel._open_crop_window(kind)
    assert len(opened) == before + 1
    return opened[-1]


def _close(opened, *lists):
    """Close the crop windows still open (Close: they delete themselves,
    as in the program; one kept would keep its main window in memory),
    and empty `opened` and the other lists given. (napari's
    make_napari_viewer shares the test's monkeypatch, which is undone only
    after napari has counted the viewers left: a window or panel still in
    a list that a patched function holds would count as a leak.)"""
    for window in opened:
        try:
            window.reject()
        except RuntimeError:              # deleted already (after Crop)
            pass
    for found in (opened, *lists):
        found.clear()


def _wait_done(panel, qtbot):
    def done():
        assert not panel._busy
        assert panel.status.text().startswith("Done."), panel.status.text()
    qtbot.waitUntil(done, timeout=60_000)


def test_the_two_buttons(tool_window, qtbot):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        make_test_image(tmp / "src.zarr")
        stack = tmp / "stack.tif"
        tifffile.imwrite(stack, np.zeros((4, 16, 16), np.uint16),
                         photometric="minisblack")      # planes, not RGB
        viewer, panel = tool_window()
        try:
            assert panel.zarr_button.text() == "Crop and save as OME-Zarr…"
            assert panel.tiff_button.text() == "Crop and save as TIFF…"
            assert not panel.zarr_button.isEnabled()
            assert not panel.tiff_button.isEnabled()
            from volume_cropper.load_dialog import LoadChoice
            panel.open_image(tmp / "src.zarr", choice=LoadChoice())
            qtbot.wait(300)
            assert panel.zarr_button.isEnabled()
            assert panel.tiff_button.isEnabled()
            assert ".zarr" in panel.zarr_button.toolTip()
            items = panel.tiff_level_items()
            assert items[0][0].startswith("full resolution: ")
            assert items[1][0].startswith("level 1: ")
            assert [k for _, k in items] == list(range(len(items)))
            panel._set_busy(True)                  # as when a crop starts
            assert not panel.zarr_button.isEnabled()
            assert not panel.tiff_button.isEnabled()
            panel._set_busy(False)
            assert panel.zarr_button.isEnabled()
            # a file read into memory: its crops are TIFFs
            from volume_cropper import file_images as fi
            panel.open_image(stack, file_choice=fi.FileChoice())
            qtbot.wait(300)
            assert not panel.zarr_button.isEnabled()
            assert panel.tiff_button.isEnabled()
            assert "Only for an OME-Zarr" in panel.zarr_button.toolTip()
            assert panel.tiff_level_items() == []
            request = panel.crop_request("tiff")
            assert request.tiff_level is None and request.whole
        finally:
            viewer.close()
            qtbot.wait(300)


def test_a_window_starts_with(tool_window, qtbot, monkeypatch):
    """The starting choices: regions, channels, folder, TIFF resolution
    and compression from Settings, Overwrite unticked; then the list and
    the total follow the ticks."""
    from volume_cropper.crop_window import TIFF, WHOLE, ZARR
    with _OwnSettings(), tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        make_test_image(tmp / "src.zarr")
        image = vc.open_image(tmp / "src.zarr")
        sizes = [level.scale[-1] for level in image.levels]
        settings.update(compress_tiffs=True, crop_windows={
            "folder": str(tmp / "start"), "tiff_level": "size",
            "tiff_voxel": sizes[1] * 1.01})              # level 2
        viewer, panel = _open(tool_window, qtbot, tmp / "src.zarr")
        opened = []
        try:
            # no region: the OME-Zarr window says so, the TIFF window
            # offers the whole image, ticked
            window = _window(panel, ZARR, monkeypatch, opened)
            assert window.region_list.count() == 0
            assert window.note.isVisibleTo(window)
            assert not window.crop_button.isEnabled()
            window.reject()                              # Close
            qtbot.wait(100)
            assert sip.isdeleted(window), "a closed crop window is kept"
            window = _window(panel, TIFF, monkeypatch, opened)
            assert window.ticked() == [WHOLE]
            assert window.region_list.item(0).text().startswith(
                "Whole image")
            assert window.crop_button.isEnabled()
            _regions(panel, "a", "b", "c")
            # none selected: all ticked; the whole image offered, unticked
            request = panel.crop_request(ZARR)
            assert request.regions == [0, 1, 2]
            assert request.out_dir == str(tmp / "start")
            assert request.channels is None and not request.overwrite
            tiff = panel.crop_request(TIFF)
            assert not tiff.whole and tiff.tiff_level == 2 and tiff.compress
            # one selected: only that one
            panel.box_list.setCurrentRow(1)
            assert panel.crop_request(ZARR).regions == [1]
            assert panel.crop_request(ZARR, all_regions=True).regions == [
                0, 1, 2]
            window = _window(panel, TIFF, monkeypatch, opened)
            assert [window.items[r].index
                    for r in range(window.region_list.count())] == [
                WHOLE, 0, 1, 2]
            assert window.ticked() == [1]
            assert window.folder_edit.text() == str(tmp / "start")
            assert window.level_combo.currentData() == 2
            assert window.compress_check.isChecked()
            assert not window.overwrite_check.isChecked()
            assert len(window.channel_checks) == 3
            assert all(c.isChecked() for c in window.channel_checks)
            assert window.request().channels is None
            # sizes and total follow the channels and the resolution
            size = window.items[2].size
            assert "1 TIFF," in window.total_label.text()
            window.channel_checks[0].setChecked(False)
            assert window.items[2].size * 3 == size * 2
            assert window.request().channels == [1, 2]
            assert window.ticked() == [1]                    # kept
            window.level_combo.setCurrentIndex(0)
            assert window.items[2].size > size
            window._tick_all(True)
            assert window.ticked() == [WHOLE, 0, 1, 2]
            assert "4 TIFFs," in window.total_label.text()
            window._tick_all(False)
            assert window.total_label.text() == "No TIFF ticked."
            assert not window.crop_button.isEnabled()
            window._tick_all(True)
            for check in window.channel_checks:
                check.setChecked(False)
            assert window.total_label.text() == "Tick at least one channel."
            assert not window.crop_button.isEnabled()
            # the region names are shown as they are (plain text)
            panel.boxes[0].name = "<b>a&b</b>"
            window = _window(panel, ZARR, monkeypatch, opened)
            assert window.region_list.item(0).text().startswith(
                "<b>a&b</b>: ")
        finally:
            _close(opened)
            viewer.close()
            qtbot.wait(300)


def test_tiff_window_saves_the_ticked_crops(tool_window, qtbot,
                                            monkeypatch):
    """Crop in the TIFF window: one TIFF per ticked crop (here a region
    and the whole image) at the level chosen, with the channel ticked, the
    same pixels as the source's level; nothing else is written."""
    from qtpy.QtCore import Qt
    from volume_cropper.crop_window import TIFF, WHOLE, ZARR
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        make_test_image(tmp / "src.zarr")
        viewer, panel = _open(tool_window, qtbot, tmp / "src.zarr")
        opened = []
        try:
            _regions(panel, "cube", "other")
            panel.box_list.setCurrentRow(0)
            window = _window(panel, TIFF, monkeypatch, opened)
            window.level_combo.setCurrentIndex(1)
            for k in (0, 2):
                window.channel_checks[k].setChecked(False)
            rows = [window.items[r].index
                    for r in range(window.region_list.count())]
            window.region_list.item(rows.index(WHOLE)).setCheckState(
                Qt.CheckState.Checked)
            assert sorted(window.ticked()) == [WHOLE, 0]
            window.folder_edit.setText(str(tmp / "out"))
            window.crop_button.click()
            assert window.result() == window.DialogCode.Accepted
            _wait_done(panel, qtbot)
            assert [r.problems for r in panel.last_results] == [[], []]
            assert sorted(p.name for p in (tmp / "out").iterdir()) == [
                "src_cube_level1.tif", "src_whole_image_level1.tif"]
            status = panel.status.text()
            assert "src_cube_level1.tif: level 1" in status, status
            # the pixels: channel 1 of the source's level 1
            source = vc.open_image(tmp / "src.zarr")
            box = vc.CropBox("cube", dict(panel.boxes[0].ranges),
                             channels=[1])
            plan = vc.tiff_plan(source, box, 1)
            k = vc.tiff_level_for(plan, 1)
            level = source.levels[plan.level_indices[k]].array
            index = tuple(slice(a, b) for a, b in
                          zip(plan.starts[k], plan.stops[k]))
            expected = np.asarray(level[(slice(1, 2),) + index[1:]])
            written = tifffile.imread(tmp / "out" / "src_cube_level1.tif")
            assert np.array_equal(np.squeeze(written), np.squeeze(expected))
            # the regions keep their own channels (all)
            assert panel.boxes[0].channels is None
            # the next window starts in that folder
            assert panel.output_folder == str(tmp / "out")
            assert panel.crop_request(ZARR).out_dir == str(tmp / "out")
        finally:
            _close(opened)
            viewer.close()
            qtbot.wait(300)


def test_zarr_crops_keep_the_channels_asked_for(tool_window, qtbot):
    """(0.24.0) The channels of a run apply to every region; the regions'
    own channels (from a regions file) are not used and not changed."""
    from volume_cropper.crop_window import ZARR
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        data = make_test_image(tmp / "src.zarr")
        viewer, panel = _open(tool_window, qtbot, tmp / "src.zarr")
        try:
            _regions(panel, "a", "b")
            panel.boxes[0].channels = [0]
            panel.boxes[1].channels = [1, 2]
            assert panel.crop(ZARR, all_regions=True, out_dir=str(tmp / "out"),
                              channels=[2])
            _wait_done(panel, qtbot)
            assert [r.problems for r in panel.last_results] == [[], []]
            source = vc.open_image(tmp / "src.zarr")
            for k, name in enumerate(("a", "b")):
                crop = vc.open_image(tmp / "out" / f"src_{name}.zarr")
                written = np.asarray(crop.levels[0].array)
                assert written.shape[0] == 1, name
                plan = vc.plan_crop(source, vc.CropBox(
                    name, dict(panel.boxes[k].ranges), channels=[2]))
                index = tuple(slice(a, b) for a, b in
                              zip(plan.starts[0][1:], plan.stops[0][1:]))
                assert np.array_equal(written[0], data[(2,) + index]), name
            assert panel.boxes[0].channels == [0]
            assert panel.boxes[1].channels == [1, 2]
        finally:
            viewer.close()
            qtbot.wait(300)


def test_the_checks_say_why_nothing_happens(tool_window, qtbot,
                                            monkeypatch):
    """(0.23.6's messages, now from the crop windows) No image, no region,
    no region ticked, no folder, outputs that exist (Overwrite then
    replaces them); shown over the window that asked."""
    from volume_cropper import crop_gui
    from volume_cropper.crop_window import TIFF, ZARR, CropRequest
    told, warned = [], []
    monkeypatch.setattr(crop_gui.QMessageBox, "information",
                        lambda parent, title, text, *args:
                        told.append((parent, title, text)))
    monkeypatch.setattr(crop_gui.QMessageBox, "warning",
                        lambda parent, title, text, *args:
                        warned.append((parent, title, text)))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        make_test_image(tmp / "src.zarr")
        viewer, panel = tool_window()
        opened = []
        try:
            assert panel.crop() is False
            assert told[-1][1:] == ("Crop", "Open an image first.")
            from volume_cropper.load_dialog import LoadChoice
            panel.open_image(tmp / "src.zarr", choice=LoadChoice())
            qtbot.wait(300)
            assert panel.crop() is False
            assert told[-1][1:] == ("Crop and save as OME-Zarr",
                                    "Draw a crop region first: press New "
                                    "region.")
            assert panel.crop(TIFF) is False                 # whole image
            assert told[-1][1:] == ("Crop and save as TIFF",
                                    "Choose an output folder first.")
            _regions(panel, "a")
            window = _window(panel, ZARR, monkeypatch, opened)
            assert panel.start_crop(CropRequest(ZARR, out_dir=str(tmp)),
                                    parent=window) is False
            assert told[-1] == (window, "Crop and save as OME-Zarr",
                                "Tick a crop region first.")
            assert len(told) == 4
            # outputs that exist: refused, then replaced with Overwrite
            assert panel.crop(ZARR, out_dir=str(tmp / "out"))
            _wait_done(panel, qtbot)
            window.folder_edit.setText(str(tmp / "out"))
            window.crop_button.click()
            assert warned[-1][:2] == (window, "Output exists")
            assert "src_a.zarr" in warned[-1][2]
            assert window.result() != window.DialogCode.Accepted
            window.overwrite_check.setChecked(True)
            window.crop_button.click()
            assert window.result() == window.DialogCode.Accepted
            _wait_done(panel, qtbot)
            assert [r.problems for r in panel.last_results] == [[]]
            assert len(warned) == 1
        finally:
            _close(opened, told, warned)
            viewer.close()
            qtbot.wait(300)


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__]))
