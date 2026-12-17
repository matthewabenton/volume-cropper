"""Tests for the 0.16.0 panel: settings remembered between sessions, the
collapsible parts, the tool's layers out of napari's layer list, and the
parts that show only when needed (hidden windows).

Run with ``python -m pytest tests/test_settings.py`` (or this file alone; both use
a settings file of their own, never the user's). They check that:
- settings are saved and read back (unknown keys and broken files give the
  defaults), and a new window starts with them (parts open or closed,
  Compress TIFFs, Link zoom/pan, napari's panels, the Ranges part hidden);
- (0.24.0) the Settings dialog has tabs, the memory cache with its "used"
  figure and Clear cache; OK applies Link zoom/pan, napari's panels and
  the Ranges part to every open window at once;
- opening or closing a part is remembered for the next window;
- napari's layer list hides the views' own layers (region lines,
  crosshair, preview, shading) but lists the channels and "crop regions";
  with the setting, it lists them all;
- the polygons part shows only for a region with polygons; the region list
  grows with its regions (2 to 6 rows); (0.24.0) Save regions is next to
  Load regions and the Output part has the two crop buttons; the Settings
  dialog gives back what was chosen (also the Crop windows tab).
"""

from pathlib import Path

import json
import os
import tempfile

from volume_cropper import settings
from volume_cropper import core as vc
from test_volume_cropper import make_test_image


class _OwnSettings:
    """A settings file of the test's own for the duration of a `with`."""

    def __enter__(self):
        self.saved = os.environ.get("VOLUME_CROPPER_SETTINGS")
        self.folder = tempfile.mkdtemp()
        os.environ["VOLUME_CROPPER_SETTINGS"] = os.path.join(
            self.folder, "settings.json")
        return Path(os.environ["VOLUME_CROPPER_SETTINGS"])

    def __exit__(self, *exc):
        if self.saved is None:
            os.environ.pop("VOLUME_CROPPER_SETTINGS", None)
        else:
            os.environ["VOLUME_CROPPER_SETTINGS"] = self.saved


def test_settings_saved_and_read_back():
    with _OwnSettings() as path:
        assert settings.load() == settings.DEFAULTS
        assert settings.update(compress_tiffs=True,
                               sections={"view": False})["compress_tiffs"]
        values = settings.load()
        assert values["compress_tiffs"] is True
        assert values["sections"]["view"] is False
        assert values["sections"]["output"] is True       # the others kept
        # (0.18.0) the file keeps only what differs from the defaults, so
        # that new defaults reach those who have not chosen otherwise
        assert json.loads(path.read_text()) == {
            "compress_tiffs": True, "sections": {"view": False}}
        path.write_text(json.dumps({"compress_tiffs": "yes", "other": 1,
                                    "sections": {"view": "no"}}))
        values = settings.load()                 # wrong types: the defaults
        assert values["compress_tiffs"] is False
        assert values["sections"]["view"] is True
        path.write_text("{ not json")
        assert settings.load() == settings.DEFAULTS


def test_napari_panels_hidden_at_first():
    """(0.18.0) napari's layer panels are hidden at first, also for a
    settings file of 0.16-0.17 that kept them shown under the old key
    "napari_panels" (the panel has the controls needed now)."""
    with _OwnSettings():
        assert settings.load()["napari_layer_panels"] is False
        settings.path().parent.mkdir(parents=True, exist_ok=True)
        settings.path().write_text('{"napari_panels": true}',
                                   encoding="utf-8")
        assert settings.load()["napari_layer_panels"] is False
        assert settings.load()["sections"]["channels"] is True


def test_new_window_starts_with_the_settings(tool_window, qtbot):
    with _OwnSettings():
        settings.update(compress_tiffs=True, link_views=False,
                        napari_layer_panels=True,
                        sections={"view": False, "find": True})
        viewer, panel = tool_window()
        try:
            assert not panel.sections["view"].is_open()
            assert panel.sections["find"].is_open()
            assert panel.sections["output"].is_open()
            # (0.24.0) Compress TIFFs: read by the TIFF crop window when
            # it opens (test_crop_windows.py)
            assert panel._settings["compress_tiffs"] is True
            assert not panel.ortho.link_cameras
            assert not viewer.window._qt_viewer.dockLayerList.isHidden()
            # (0.24.0) the Ranges part is hidden unless switched on
            assert panel.sections["ranges"].isHidden()
            # opening a part is remembered for the next window
            panel.sections["view"].header.click()
            assert settings.load()["sections"]["view"] is True
        finally:
            viewer.close()
            qtbot.wait(300)


def test_new_window_starts_with_the_autocropper_and_view_options(tool_window, qtbot):
    """(0.18.0, the user's wish) The Autocropper's and the View part's
    options a new window starts with, from the settings; values of the
    wrong type (or unknown entries) are ignored; the dialog shows and
    gives them back."""
    from volume_cropper import crop_gui
    with _OwnSettings():
        settings.update(
            autocropper={"method": "li", "grow": False, "margin": 4,
                         "moving": False, "outline": True,
                         "outline_kind": "slices", "seed_mode": "whole",
                         "split": False,
                         "unknown": 1},
            view={"slice_planes": False,
                  "mask_mode": "grey", "outlines_3d": "all",
                  "outlines_3d_opacity": 0.6, "crosshairs": False,
                  "crop_regions": False, "crossing_marks": False,
                  "preview": "main",
                  "levels_source": "whole", "levels_log": "yes",
                  "levels_zoom": True})
        values = settings.load()
        assert values["autocropper"]["margin"] == 4      # a whole number
        assert "unknown" not in values["autocropper"]
        assert values["view"]["levels_log"] is False     # wrong type
        viewer, panel = tool_window()
        try:
            finder = panel.object_group
            assert finder.method_combo.currentData() == "li"
            assert not finder.grow_check.isChecked()
            assert finder.margin_spin.value() == 4.0
            assert not finder.moving_check.isChecked()
            assert finder.outline_check.isChecked()
            assert finder.outline_kind_combo.currentData() == "slices"
            assert finder.seed_mode_combo.currentData() == "whole"
            assert not finder.split_check.isChecked()
            assert not panel.planes_check.isChecked()
            assert panel.mask_combo.currentData() == "grey"
            assert panel.ortho.mask_mode == "grey"
            assert panel.outlines_3d_combo.currentData() == "all"
            assert panel.ortho.outlines_3d == "all"
            assert abs(panel.ortho.outlines_3d_opacity - 0.6) < 1e-9
            assert not panel.crosshairs_check.isChecked()
            assert not panel.boxes_check.isChecked()
            assert not panel.marks_check.isChecked()           # (0.20.0)
            assert not panel.ortho.show_marks
            assert panel.preview_combo.currentData() == "main"
            assert panel.levels.source == "whole"
            assert not panel.levels.log_check.isChecked()
            assert panel.levels.zoom_check.isChecked()         # (0.22.0)
            dialog = crop_gui.SettingsDialog()
            assert dialog.values()["view"]["levels_zoom"] is True
            given = dialog.values()
            assert given["autocropper"]["outline_kind"] == "slices"
            assert given["view"]["outlines_3d"] == "all"
            assert given["view"]["crossing_marks"] is False
            dialog.view_widgets["preview"].setCurrentIndex(0)
            assert dialog.values()["view"]["preview"] == "off"
        finally:
            viewer.close()
            qtbot.wait(300)


def test_opening_starts_with_the_settings_and_may_skip_the_dialog(tool_window, qtbot):
    """(0.18.0, the user's wish) Opening an image starts with the settings:
    the 2D resolution by voxel size (the finest level with voxels of at
    least the size given; the coarsest if none), the 3D view, the first
    channel only; with "Ask 'What to load'" off it opens at once (the
    dialog is not shown), unless the 3D view would read too much."""
    from volume_cropper import crop_gui
    from volume_cropper import ortho_views as ov
    from volume_cropper.load_dialog import LoadChoice
    with _OwnSettings(), tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        image = vc.open_image(path)
        sizes = [level.scale[-1] for level in image.levels]
        assert ov.level_for_voxel(image, sizes[1]) == 1
        assert ov.level_for_voxel(image, sizes[1] * 0.99) == 1
        assert ov.level_for_voxel(image, sizes[1] * 1.01) == 2
        assert ov.level_for_voxel(image, 1e6) == len(sizes) - 1
        settings.update(opening={"level_2d": "size",
                                 "voxel_2d": sizes[1] * 1.01,
                                 "view_3d": "auto", "voxel_3d": 8.0,
                                 "channels": "first", "ask": False,
                                 "side_2d": "auto"})
        viewer, panel = tool_window()
        saved = crop_gui.LoadDialog.exec
        shown = []
        crop_gui.LoadDialog.exec = lambda self: shown.append(1) or 0
        try:
            choice = panel._start_choice(image)
            assert choice == LoadChoice(channels=[0], level_2d=2,
                                        show_3d=True, level_3d=None)
            panel.open_image(path, ask=True)        # as Open... does
            qtbot.wait(300)
            assert not shown, "the dialog should not ask"
            assert panel.image is not None
            assert panel.ortho.level_2d == 2 and panel.ortho.show_3d
            visible = [k for k, d in enumerate(panel.ortho.display)
                       if d["visible"]]
            assert visible == [0]
            # (0.24.0) XZ and YZ start as set: Auto, all levels
            assert panel.ortho.side_level is None
            assert panel.side_combo.currentIndex() == 1
            layer = panel.ortho.views["XZ"].channel_layers[0]
            assert layer.vc_levels == tuple(range(panel.ortho.region.n_levels))
            # Ask on: the dialog asks (Cancel keeps the image open)
            settings.update(opening={"ask": True})
            panel._settings = settings.load()
            panel.open_image(path, ask=True)
            assert shown == [1]
        finally:
            crop_gui.LoadDialog.exec = saved
            viewer.close()
            qtbot.wait(300)


def test_tool_layers_hidden_in_napari_layer_list(tool_window, qtbot):
    from volume_cropper import ortho_views as ov
    from volume_cropper.load_dialog import LoadChoice
    with _OwnSettings(), tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        viewer, panel = tool_window()
        try:
            panel.open_image(Path(tmp) / "src.zarr", choice=LoadChoice())
            qtbot.wait(500)
            view = viewer.window._qt_viewer.layers
            model = view.model()
            layers = list(viewer.layers)
            hidden, listed = [], []
            for row in range(model.rowCount()):
                layer = layers[model.mapToSource(model.index(row, 0)).row()]
                (hidden if view.isRowHidden(row) else listed).append(
                    layer.name)
            assert "crosshair" in hidden and "region lines" in hidden
            assert "crop regions" in listed
            assert any(name.startswith("0:") for name in listed)
            assert all(not ov.is_helper_layer(viewer.layers[n])
                       for n in listed)
            # with the setting, every layer is listed
            values = settings.load()
            values["show_tool_layers"] = True
            panel._apply_settings(values)
            assert not any(view.isRowHidden(r)
                           for r in range(model.rowCount()))
        finally:
            viewer.close()
            qtbot.wait(300)


def test_parts_shown_when_needed(tool_window, qtbot):
    from volume_cropper import crop_gui
    from volume_cropper.load_dialog import LoadChoice
    with _OwnSettings(), tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        viewer, panel = tool_window()
        try:
            panel.open_image(Path(tmp) / "src.zarr", choice=LoadChoice())
            qtbot.wait(300)
            # the polygons part: only for a region with polygons (regions
            # made as the window makes them: all axes set, _new_box)
            plain = panel._new_box({"z": (10.0, 50.0)})
            panel._refresh(select=plain)
            assert not panel.polygon_part.isVisibleTo(panel)
            square = [(5.0, 5.0), (5.0, 20.0), (20.0, 20.0), (20.0, 5.0)]
            shaped = panel._new_box({"z": (10.0, 50.0)})
            panel.boxes[shaped].outlines = vc.normalize_outlines(
                {("y", "x"): square})
            panel._refresh(select=shaped)
            assert panel.polygon_part.isVisibleTo(panel)
            # the region list grows with its regions (2 to 6 rows)
            heights = []
            for n in (1, 3, 6, 9):
                panel.boxes = []
                for _ in range(n):
                    panel._new_box({"z": (10.0, 50.0)})
                panel._refresh(select=0)
                heights.append(panel.box_list.height())
            assert heights[0] < heights[1] < heights[2] == heights[3], heights
            # (0.24.0) Save regions next to Load regions (Crop regions);
            # the Output part has the two crop buttons, no channel boxes
            buttons = {b.text(): b for b in
                       panel.findChildren(crop_gui.QPushButton)}
            save, load = buttons["Save regions…"], buttons["Load regions…"]
            assert save.parentWidget() is load.parentWidget()
            assert abs(save.y() - load.y()) < 5
            output = panel.sections["output"].body
            assert not output.isAncestorOf(save)
            assert output.isAncestorOf(panel.zarr_button)
            assert output.isAncestorOf(panel.tiff_button)
            assert not output.findChildren(crop_gui.QCheckBox)
        finally:
            viewer.close()
            qtbot.wait(300)


def test_settings_ok_applies_to_open_windows(tool_window, qtbot):
    """(0.24.0, the user's choice) OK in Settings… applies Link zoom/pan,
    napari's layer panels and the Ranges part to every open window at
    once, also one with an image, whose zoom is not reset when Link does
    not change (the review of 2026-11-08); (0.24.0) the crop windows read
    their start (Compress TIFFs) when they open, so a window with an image
    gets it too. The memory cache is
    compared with napari's own setting, and changed only if it differs;
    the exact-level tick from the settings is what a cancelled question
    restores."""
    from volume_cropper import crop_gui
    from volume_cropper import ortho_views as ov
    from volume_cropper.load_dialog import LoadChoice
    dask = crop_gui._dask_settings()
    saved = (dask.enabled, dask.cache)
    saved_exec = crop_gui.SettingsDialog.exec
    with _OwnSettings(), tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        viewer, panel = tool_window()
        other_viewer, other = tool_window()          # a window without image
        try:
            settings.update(exact_level=True)
            panel._settings = settings.load()
            panel.open_image(Path(tmp) / "src.zarr", choice=LoadChoice())
            qtbot.wait(300)
            assert panel._view_state["exact"] is panel.exact_check.isChecked()
            # (0.24.0) the XZ/YZ list's tick too (it waits for a level)
            assert panel.side_exact_check.isChecked()
            assert not panel.side_exact_check.isEnabled()
            assert panel._view_state["side_exact"] is True
            settings.update(compress_tiffs=True)
            panel._settings = settings.load()
            assert panel.crop_request("tiff").compress is True
            camera = ov.camera(panel.ortho.views["XY"].model)
            camera.zoom = camera.zoom * 3
            zoom = camera.zoom
            dask.enabled, dask.cache = True, 4.0

            def answer(dialog):
                assert [dialog.tabs.tabText(k)
                        for k in range(dialog.tabs.count())] == list(
                            crop_gui.SettingsDialog.TABS)
                dialog.cache_spin.setValue(2.0)
                dialog.checks["napari_layer_panels"].setChecked(True)
                dialog.checks["show_ranges"].setChecked(True)
                dialog.checks["compress_tiffs"].setChecked(False)
                return 1
            crop_gui.SettingsDialog.exec = answer
            panel._open_settings()
            qtbot.wait(100)
            for window, widget in ((viewer, panel), (other_viewer, other)):
                assert not window.window._qt_viewer.dockLayerList.isHidden()
                assert not widget.sections["ranges"].isHidden()
                assert widget.ortho.link_cameras
            assert abs(camera.zoom - zoom) < 1e-6           # not reset
            # (0.24.0) the next TIFF window starts uncompressed
            assert panel.crop_request("tiff").compress is False
            assert other._settings["compress_tiffs"] is False
            assert abs(crop_gui._dask_settings().cache - 2.0) < 1e-9
            # Link switched off and on again from Settings
            values = settings.load()
            values["link_views"] = False
            panel._apply_settings(values)
            assert not panel.ortho.link_cameras
        finally:
            crop_gui.SettingsDialog.exec = saved_exec
            dask.enabled, dask.cache = saved
            other_viewer.close()
            viewer.close()
            qtbot.wait(300)


def test_settings_dialog_gives_back_the_choices():
    from volume_cropper import crop_gui
    with _OwnSettings():
        dialog = crop_gui.SettingsDialog()
        dialog.checks["compress_tiffs"].setChecked(True)
        dialog.section_checks["ranges"].setChecked(True)
        assert not dialog.checks["show_ranges"].isChecked()     # (0.24.0)
        dialog.checks["show_ranges"].setChecked(True)
        # (0.24.0) the XZ/YZ resolution new images start with
        side = dialog.opening_widgets["side_2d"]
        assert side.currentData() == "like_xy"
        side.setCurrentIndex(side.findData("auto"))
        # (0.24.0) the Crop windows tab: folder, TIFF resolution
        crop = dialog.crop_widgets
        assert crop["folder"].text() == ""
        assert not crop["tiff_voxel"].isEnabled()           # "full" first
        crop["folder"].setText("  /data/crops  ")
        crop["tiff_level"].setCurrentIndex(
            crop["tiff_level"].findData("size"))
        assert crop["tiff_voxel"].isEnabled()
        crop["tiff_voxel"].setValue(3.5)
        values = dialog.values()
        assert values["compress_tiffs"] is True
        assert values["sections"]["ranges"] is True
        assert values["show_ranges"] is True
        assert values["opening"]["side_2d"] == "auto"
        assert values["crop_windows"] == {"folder": "/data/crops",
                                          "tiff_level": "size",
                                          "tiff_voxel": 3.5}
        # (0.24.0) the memory cache's figure and Clear cache; (0.26.1) how
        # full it is, not GB
        text = dialog.cache_info.text()
        assert text in ("off", "empty", "full") or text.endswith(" % full")
        dialog._clear_cache()
        assert dialog.cache_info.text() in ("off", "empty")
        assert crop_gui._dask_cache().total_bytes == 0
        dialog.deleteLater()


def test_settings_dialog_says_what_it_is_at_the_top(qtbot):
    """(0.24.1, the user's wish of 2026-12-04) The Settings dialog starts
    with what it holds: the user's own defaults, that some are advanced,
    and where they are kept (the path as it is, as plain text), above the
    tabs."""
    from qtpy.QtCore import Qt
    from qtpy.QtWidgets import QLabel

    from volume_cropper import crop_gui
    from volume_cropper import settings
    with _OwnSettings() as where:
        dialog = crop_gui.SettingsDialog()
        qtbot.addWidget(dialog)
        layout = dialog.layout()
        top = [layout.itemAt(k).widget() for k in range(layout.count())]
        tabs_at = top.index(dialog.tabs)
        labels = [w for w in top[:tabs_at] if isinstance(w, QLabel)]
        assert len(labels) == 2, labels
        intro, kept = labels
        assert "Your own default settings" in intro.text()
        assert "advanced settings" in intro.text()
        assert kept.textFormat() == Qt.TextFormat.PlainText
        assert kept.text().startswith(f"Kept in {settings.path()} ")
        assert str(where) in kept.text()


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__]))
