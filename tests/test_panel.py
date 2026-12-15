"""Tests for the panel's 0.15.0 changes (the user's test round of
2026-11-07), in hidden windows.

Run with ``python -m pytest tests/test_panel.py`` (or this file alone). They check
that:
- the Output group has no settings for the smallest level, parallel
  workers or keeping the position any more (crops use fixed values);
- scrolling the panel with the wheel or touchpad changes no number field
  or list under the pointer (they take the wheel only when focused);
- (0.18.0) several regions, and several polygons, can be selected and
  deleted at once (asking first), and the region clicked last stays the
  selected one;
- (0.23.6) no other image is opened, and "What to load" is not changed,
  while a crop runs (0.24.0: the crop windows, TIFFs and the messages
  when there is nothing to crop are tested in test_crop_windows.py);
- (0.24.0, the user's UI feedback of 2026-12-03) the status after a crop
  no longer says what was checked (the results are in ``last_results``);
  a region's editable rectangle sits on its solid line and edits move
  only the edges dragged; a projection waits until a depth is chosen;
  napari's unused shape tools do nothing on the "crop regions" layers;
  the status bar shows the tool's keys at its right, always, and the
  position under the mouse in XZ and YZ too;
- (0.26.0) a 2D image (one z plane) shows no crosshairs, and its
  "crosshairs" tick box is greyed out.
"""

from pathlib import Path

import tempfile

import numpy as np

from volume_cropper import core as vc
from test_volume_cropper import make_test_image


def _window_with_image(tool_window, qtbot, path):
    from volume_cropper.load_dialog import LoadChoice
    viewer, panel = tool_window()
    panel.open_image(path, choice=LoadChoice())
    qtbot.wait(300)
    return viewer, panel


def test_output_settings_removed(tool_window, qtbot):
    from volume_cropper import crop_gui
    viewer, panel = tool_window()
    try:
        for name in ("min_size_spin", "workers_spin", "keep_position_check",
                     "tiff_check"):
            assert not hasattr(panel, name), name
        assert crop_gui.MIN_LEVEL_SIZE == 64 and crop_gui.WORKERS == 8
        assert crop_gui.KEEP_POSITION is True
    finally:
        viewer.close()
        qtbot.wait(300)


def test_wheel_scrolls_the_panel_not_the_values(tool_window, qtbot):
    from qtpy.QtCore import QPoint, QPointF, Qt
    from qtpy.QtGui import QWheelEvent
    from qtpy.QtWidgets import QAbstractSpinBox, QApplication, QComboBox

    with tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        viewer, panel = _window_with_image(tool_window, qtbot, Path(tmp) / "src.zarr")
        try:
            panel._add_box()                     # range fields appear
            qtbot.wait(300)
            fields = (panel.findChildren(QAbstractSpinBox)
                      + panel.findChildren(QComboBox))
            assert fields
            for field in fields:                 # also the ones made later
                assert field.property("vc_wheel_guard"), field
                assert field.focusPolicy() == Qt.FocusPolicy.StrongFocus
            spin = panel.range_spins[next(iter(panel.range_spins))][0]
            before = spin.value()
            event = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0),
                                QPoint(0, -120),
                                Qt.MouseButton.NoButton,
                                Qt.KeyboardModifier.NoModifier,
                                Qt.ScrollPhase.NoScrollPhase, False)
            QApplication.sendEvent(spin, event)
            qtbot.wait(100)
            assert spin.value() == before, "the wheel changed a value"
        finally:
            viewer.close()
            qtbot.wait(300)


def test_no_other_image_while_a_crop_runs(tool_window, qtbot, monkeypatch):
    """(0.23.6, the review of 0.23.5) While a crop runs, Open… and "What
    to load…" are off, and opening another image (also from code or the
    plugin) or choosing again what to load is refused with a message:
    opening closes the image the crop is reading (a zipped image's file).
    The regions can still be edited (the crop works on a copy)."""
    from volume_cropper import crop_gui
    from volume_cropper.load_dialog import LoadChoice
    told = []
    monkeypatch.setattr(crop_gui.QMessageBox, "information",
                        lambda parent, title, *args: told.append(title))
    monkeypatch.setattr(crop_gui, "_choose",
                        lambda *args, **kwargs: "Discard them")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        make_test_image(tmp / "src.zarr")
        make_test_image(tmp / "other.zarr")
        viewer, panel = _window_with_image(tool_window, qtbot,
                                           tmp / "src.zarr")
        try:
            image = panel.image
            assert panel.open_button.isEnabled()
            assert panel.load_button.isEnabled()
            panel._set_busy(True)                 # as when a crop starts
            assert not panel.open_button.isEnabled()
            assert not panel.load_button.isEnabled()
            assert panel.cancel_button.isEnabled()
            panel.open_image(tmp / "other.zarr", choice=LoadChoice())
            panel._change_what_to_load()
            assert panel.open_layers([]) is False
            assert told == ["A crop is running"] * 3
            assert panel.image is image
            panel._add_box()                      # regions: still editable
            assert len(panel.boxes) == 1
            panel._set_busy(False)                # as when it has finished
            assert panel.open_button.isEnabled()
            assert panel.load_button.isEnabled()
            panel.open_image(tmp / "other.zarr", choice=LoadChoice())
            qtbot.wait(300)
            assert panel.image is not image
            assert panel.image.path.name == "other.zarr"
        finally:
            viewer.close()
            qtbot.wait(300)


def test_crossing_marks_in_their_views_colours(tool_window, qtbot):
    """0.16.0: the × marks in a view are drawn in the colour of the view
    whose polygon they come from (blue XY, green XZ, red YZ)."""
    from volume_cropper import ortho_views as ov
    with tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        viewer, panel = _window_with_image(tool_window, qtbot, Path(tmp) / "src.zarr")
        try:
            ortho = panel.ortho
            xz, yz = ortho.views["XZ"].plane, ortho.views["YZ"].plane

            def polygon(plane, ranges):
                (a0, a1), (b0, b1) = (ranges[plane[0]], ranges[plane[1]])
                return [(a0, b0), (a0, b1), (a1, b1), (a1, b0)]

            ranges = {"z": (10.0, 70.0), "y": (5.0, 30.0), "x": (5.0, 25.0)}
            box = vc.CropBox("b", outlines={
                tuple(xz): {15.0: polygon(xz, ranges)},
                tuple(yz): {12.0: polygon(yz, ranges)}})
            ortho.cursor["z"] = 40.0
            # zoom 10 screen pixels per µm: the marks (20-25 µm apart) are
            # far from crowded, so none is thinned out (0.20.0)
            segments, colors = ortho._crossing_marks(box, ortho.views["XY"],
                                                     10.0)
            assert len(segments) == 8 and len(colors) == 8   # 4 crosses
            # each cross in its own view's colour (the review of 2026-11-08:
            # comparing only the set of colours would pass swapped colours):
            # the XZ polygon (slice y = 15) crosses the XY slice at y = 15,
            # the YZ polygon (slice x = 12) at x = 12
            want = {view: np.round(ov.rgba(ov.PLANE_COLORS[view]), 3)
                    for view in ("XZ", "YZ")}
            centres = np.asarray(segments).mean(axis=1)       # (y, x)
            for (y, x), color in zip(centres, colors):
                view = "XZ" if np.isclose(y, 15.0) else "YZ"
                assert view == "XZ" or np.isclose(x, 12.0), (y, x)
                assert np.allclose(np.round(color, 3), want[view]), \
                    (y, x, color)
        finally:
            viewer.close()
            qtbot.wait(300)


def test_thin_points():
    """0.20.0: thin_points keeps points that are far enough apart, and
    about one per `spacing` along a crowded row."""
    from volume_cropper import ortho_views as ov
    far = np.array([[0.0, 0.0], [0.0, 10.0], [10.0, 0.0]])
    assert list(ov.thin_points(far, 5.0)) == [0, 1, 2]
    row = np.stack([np.arange(10.0), np.zeros(10)], axis=1)[::-1]  # reversed
    kept = ov.thin_points(row, 3.0)
    # taken in order of the first coordinate: 0, 3, 6, 9 (indices reversed)
    assert sorted(row[kept, 0]) == [0.0, 3.0, 6.0, 9.0]
    assert len(ov.thin_points(np.zeros((0, 2)), 3.0)) == 0


def test_crossing_marks_thinned_and_switched_off(tool_window, qtbot):
    """0.20.0 (the user's choice, A and D): where × marks crowd, as with
    the Autocropper's 40 outlines per slice, the marks of each view are
    thinned to ov.MARK_SPACING on screen, but a view's marks never hide
    another view's; zooming in brings them all back; View: Show "× marks"
    switches them off."""
    from volume_cropper import ortho_views as ov
    with tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        viewer, panel = _window_with_image(tool_window, qtbot, Path(tmp) / "src.zarr")
        try:
            ortho = panel.ortho
            view = ortho.views["XZ"]
            xy, yz = ortho.views["XY"].plane, ortho.views["YZ"].plane
            # 40 XY polygons, 1 µm apart in z (each the rectangle y 5-30,
            # x 5-25), and one YZ polygon at x = 6, next to their x = 5 edge
            rect = {"y": (5.0, 30.0), "x": (5.0, 25.0), "z": (10.0, 70.0)}

            def polygon(plane):
                (a0, a1), (b0, b1) = rect[plane[0]], rect[plane[1]]
                return [(a0, b0), (a0, b1), (a1, b1), (a1, b0)]

            box = vc.CropBox("b", outlines={
                tuple(xy): {10.0 + k: polygon(xy) for k in range(40)},
                tuple(yz): {6.0: polygon(yz)}})
            ortho.cursor["y"] = 15.0           # the XZ view's slice
            plane = tuple(view.plane)
            ix = plane.index("x")

            def marks(zoom):
                segments, colors = ortho._crossing_marks(box, view, zoom)
                centres = np.asarray(segments).mean(axis=1)[: len(segments)
                                                            // 2]
                return centres, colors[: len(segments) // 2]

            # zoomed in far (spacing 0.3 µm): every mark, 2 per XY polygon
            # and 2 from the YZ polygon (where it crosses z = 10 and 70)
            centres, _ = marks(100.0)
            assert len(centres) == 82, len(centres)
            # 1 screen pixel per µm (spacing 30 µm): the XY marks thinned
            centres, colors = marks(1.0)
            from_yz = np.isclose(centres[:, ix], 6.0)
            assert from_yz.sum() == 2, "a view's marks hid another view's"
            xy_marks = centres[~from_yz]
            assert 2 <= len(xy_marks) < 10, len(xy_marks)
            gaps = np.linalg.norm(xy_marks[:, None] - xy_marks[None], axis=2)
            assert gaps[np.triu_indices(len(xy_marks), 1)].min() \
                >= ov.MARK_SPACING - 1e-9
            yz_color = np.round(ov.rgba(ov.PLANE_COLORS["YZ"]), 3)
            assert np.allclose(np.round(colors[from_yz], 3), yz_color)
            # switched off in the panel (View: Show "× marks")
            panel.marks_check.setChecked(False)
            assert not ortho.show_marks
            assert len(ortho._crossing_marks(box, view, 1.0)[0]) == 0
            panel.marks_check.setChecked(True)
            assert len(marks(1.0)[0]) == len(centres)
        finally:
            viewer.close()
            qtbot.wait(300)


def test_layer_list_row_without_data(tool_window, qtbot):
    """The user's report (2026-11-08): opening another image ended in
    "AttributeError: 'NoneType' object has no attribute 'height'" in
    napari's LayerDelegate._paint_loading, which napari reaches for a row
    whose layer has just gone (it then gives no data). The window's guard
    skips the loading indicator for such a row; napari's own code alone
    fails as the user saw (if it no longer does, napari has fixed it and
    crop_gui._guard_layer_list can go)."""
    from napari._qt.containers._layer_delegate import LayerDelegate
    from qtpy.QtGui import QPainter, QPixmap, QStandardItem, QStandardItemModel
    from qtpy.QtWidgets import QStyleOptionViewItem

    viewer, panel = tool_window()
    try:
        delegate = viewer.window._qt_viewer.layers.itemDelegate()
        assert getattr(delegate, "_volume_cropper_guard", False)
        model = QStandardItemModel(1, 1)       # a row without any data
        model.setItem(0, 0, QStandardItem())
        index = model.index(0, 0)
        pixmap = QPixmap(120, 40)
        painter = QPainter(pixmap)
        try:
            delegate._paint_loading(painter, QStyleOptionViewItem(), index)
            try:
                LayerDelegate._paint_loading(delegate, painter,
                                             QStyleOptionViewItem(), index)
            except AttributeError as err:
                assert "height" in str(err)
            else:
                raise AssertionError("napari's _paint_loading copes now")
        finally:
            painter.end()
    finally:
        viewer.close()
        qtbot.wait(300)


def test_stacks_of_three_or_four_planes_open(tool_window, qtbot):
    """(0.24.0, found by the visible check of 2026-12-03) A stack of 3 or
    4 planes, 30 pixels or more wide: the YZ view has z last, which napari
    took for RGB(A) colours (its guess when not told), so the layer was 2D
    and opening failed. Every view's layers are 3D and not RGB."""
    import tifffile

    from volume_cropper import file_images as fi
    with tempfile.TemporaryDirectory() as tmp:
        viewer, panel = tool_window()
        try:
            for planes in (3, 4):
                path = Path(tmp) / f"stack{planes}.tif"
                tifffile.imwrite(path, np.zeros((planes, 40, 40), np.uint16),
                                 photometric="minisblack")
                panel.open_image(path, file_choice=fi.FileChoice())
                qtbot.wait(300)
                assert panel.image is not None
                assert panel.image.levels[0].array.shape == (planes, 40, 40)
                for name in ("XY", "XZ", "YZ"):
                    layer = panel.ortho.views[name].channel_layers[0]
                    assert layer.ndim == 3 and not layer.rgb, (planes, name)
        finally:
            viewer.close()
            qtbot.wait(300)


def test_no_crosshairs_on_a_2d_image(tool_window, qtbot):
    """(0.26.0, the user's wish of 2026-12-14) A 2D image (one z plane)
    shows only the XY view, so its crosshair lines would mark nothing: they
    are hidden and the "crosshairs" tick box is greyed out (still ticked).
    The next 3D image shows them again, and the tick box works again."""
    import tifffile

    from volume_cropper import file_images as fi
    with tempfile.TemporaryDirectory() as tmp:
        viewer, panel = tool_window()
        try:
            flat = Path(tmp) / "flat.tif"
            tifffile.imwrite(flat, np.zeros((40, 40), np.uint16),
                             photometric="minisblack")
            panel.open_image(flat, file_choice=fi.FileChoice())
            qtbot.wait(300)
            assert panel.image is not None and panel.ortho.flat
            crosshair = panel.ortho.views["XY"].crosshair
            assert not crosshair.visible
            assert not panel.crosshairs_check.isEnabled()
            assert panel.crosshairs_check.isChecked()
            assert "2D image" in panel.crosshairs_check.toolTip()
            panel.ortho.set_crosshairs(True)     # as the tick box would
            assert not crosshair.visible

            stack = Path(tmp) / "stack.tif"
            tifffile.imwrite(stack, np.zeros((5, 40, 40), np.uint16),
                             photometric="minisblack")
            panel.open_image(stack, file_choice=fi.FileChoice())
            qtbot.wait(300)
            assert not panel.ortho.flat
            assert panel.crosshairs_check.isEnabled()
            assert "2D image" not in panel.crosshairs_check.toolTip()
            for name in ("XY", "XZ", "YZ"):
                assert panel.ortho.views[name].crosshair.visible, name
            panel.crosshairs_check.setChecked(False)
            assert not panel.ortho.views["XY"].crosshair.visible
        finally:
            viewer.close()
            qtbot.wait(300)


def test_polygon_without_area_is_refused(tool_window, qtbot):
    """(The user's choice of 2026-11-10) A polygon with (almost) no area,
    e.g. three clicks on a line, is not used (the shape would narrow to
    nothing there): no region is made, and the panel says why; an edit
    that flattens a polygon leaves it as it was."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            flat = [(10.0, 5.0), (10.0, 10.0), (10.0, 15.0)]
            panel._box_added({"y": (10.0, 10.0), "x": (5.0, 15.0)},
                             ("y", "x"), flat)
            qtbot.wait(300)
            assert panel.boxes == [], panel.boxes
            assert "no area" in panel.status.text()
            good = [(5.0, 5.0), (5.0, 15.0), (15.0, 15.0), (15.0, 5.0)]
            panel._box_added({"y": (5.0, 15.0), "x": (5.0, 15.0)},
                             ("y", "x"), good)
            qtbot.wait(300)
            box = panel.boxes[0]
            before = vc.normalize_outlines(box.outlines)
            plane, keys = next(iter(box.outlines.items()))
            key = next(iter(keys))
            panel._boxes_changed({0: ({}, flat, key)}, plane)
            qtbot.wait(300)
            assert vc.normalize_outlines(box.outlines) == before
        finally:
            viewer.close()
            qtbot.wait(300)


def test_level_shown_with_channel_0_hidden(tool_window, qtbot):
    """(The 0.17.0 review) napari does not load hidden layers, and the
    level shown was taken from channel 0: with it hidden, the views'
    titles and the "Auto" entry kept an old level (or none)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            ortho.set_channel_visible(0, False)
            qtbot.wait(300)
            ortho.set_2d_level(1, False)
            qtbot.wait(300)
            xy = ortho.views["XY"]
            assert ortho.current_level(xy) == 1
            assert ortho._levels_shown.get("XY") == 1
            assert "level 1" in xy.title.text(), xy.title.text()
        finally:
            viewer.close()
            qtbot.wait(300)


def test_select_several_regions_and_polygons_and_delete(tool_window, qtbot):
    """(0.18.0, the user's wish) Several regions, and several polygons,
    can be selected (Ctrl/Shift+click, Ctrl+A) and deleted at once; the
    panel asks first if there are several. The region clicked last is the
    selected region (in bold); refreshing the panel keeps the others
    selected; Ctrl+click on the selected region takes it out, and the last
    one still selected becomes the selected region."""
    from volume_cropper import crop_gui
    from qtpy.QtCore import QItemSelectionModel
    confirm = crop_gui._confirm
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            for k in range(4):
                panel._new_box({"y": (5.0 + k, 30.0), "x": (5.0, 30.0)})
            panel._refresh(select=0)
            regions = panel.box_list

            def selected_rows(widget):
                return {widget.row(item) for item in widget.selectedItems()}

            # as Ctrl+click on rows 1 and 3 would (row 3 last)
            regions.item(1).setSelected(True)
            regions.item(3).setSelected(True)
            regions.setCurrentRow(
                3, QItemSelectionModel.SelectionFlag.NoUpdate)
            qtbot.wait(100)
            assert panel._selected() == 3
            assert selected_rows(regions) == {0, 1, 3}
            assert regions.item(3).font().bold()
            assert not regions.item(0).font().bold()
            panel._refresh(select=3)           # e.g. after a drawing
            assert selected_rows(regions) == {0, 1, 3}
            # Ctrl+click on the selected region takes it out
            regions.item(3).setSelected(False)
            qtbot.wait(100)
            assert panel._selected() == 1, panel._selected()
            assert selected_rows(regions) == {0, 1}
            assert regions.item(1).font().bold()

            # Delete asks first: "No" keeps both, "Yes" deletes both
            asked = []
            crop_gui._confirm = lambda *a: asked.append(a[2]) or False
            panel._remove_box()
            assert len(panel.boxes) == 4
            assert "Delete 2 crop regions (crop01, crop02)" in asked[0], asked
            crop_gui._confirm = lambda *a: asked.append(a[2]) or True
            panel._remove_box()
            assert [b.name for b in panel.boxes] == ["crop03", "crop04"]
            assert panel._selected() == -1 and not regions.selectedItems()
            # one region: deleted without a question
            asked.clear()
            panel._refresh(select=0)
            panel._remove_box()
            assert asked == [] and [b.name for b in panel.boxes] == ["crop04"]

            # polygons on three slices; two of them deleted at once
            box = panel.boxes[0]
            square = [(8.0, 8.0), (8.0, 25.0), (25.0, 25.0), (25.0, 8.0)]
            box.outlines = {("y", "x"): {20.0: square, 40.0: square,
                                         60.0: square}}
            panel._refresh(select=0)
            polygons = panel.polygon_list
            assert polygons.count() == 3
            polygons.item(0).setSelected(True)
            polygons.item(2).setSelected(True)
            asked.clear()
            panel._delete_polygon()
            assert len(asked) == 1 and "Delete 2 polygons" in asked[0], asked
            assert list(box.outlines[("y", "x")]) == [40.0], box.outlines
            assert polygons.count() == 1
            # a single polygon: no question
            asked.clear()
            polygons.setCurrentRow(0)
            panel._delete_polygon()
            assert asked == [] and not box.outlines, box.outlines
        finally:
            crop_gui._confirm = confirm
            viewer.close()
            qtbot.wait(300)


def test_level_shown_while_another_image_opens_at_a_coarse_level(tool_window, qtbot):
    """(0.18.0, the user's IndexError of 2026-11-13) Opening a second image
    at level 3 sets that choice before the first image's layers are
    replaced; a layer of the first one showing its level 1 then reported
    levels[1] of the new choice [3]. Each layer now keeps the levels it was
    built with; then opening at level 3 works and fits the views."""
    from volume_cropper.load_dialog import LoadChoice
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            n = ortho.region.n_levels
            assert n >= 2
            # (XY: since 0.24.0 XZ and YZ hold only XY's level, Like XY)
            view = ortho.views["XY"]
            layer = view.channel_layers[0]
            assert layer.vc_levels == tuple(range(n))      # Auto: all
            layer._data_level = 1      # (napari's, as when zoomed out)
            ortho.level_2d = n - 1     # (as _load sets it, before set_image)
            assert ortho.current_level(view) == 1          # the layer's own
            ortho._levels_shown.pop("XY", None)
            ortho._on_level_shown(view)                    # (raised before)
            assert ortho._levels_shown["XY"] == 1
            # the whole opening at the coarsest level
            panel.open_image(path, choice=LoadChoice(level_2d=n - 1))
            qtbot.wait(300)
            assert ortho.views["XZ"].channel_layers[0].vc_levels == (n - 1,)
            assert set(ortho._levels_shown.values()) == {n - 1}
        finally:
            viewer.close()
            qtbot.wait(300)


def test_opening_zooms_to_the_chosen_level(tool_window, qtbot):
    """(0.18.0, the user's wish) Opening with a chosen 2D resolution zooms
    the 2D views in to one voxel of that level per screen pixel, centred on
    the image (napari then shows that level); with Auto, or if the image
    fits anyway, they stay fitted; changing the resolution later keeps the
    zoom (only on opening)."""
    from volume_cropper import ortho_views as ov
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            # small canvases, so that the image does not fit at level 0
            for name in ov.VIEWS_2D:
                ortho.views[name].model.canvas.size = (60, 60)

            def opened(level):
                ortho.level_2d = level
                ortho.reset_cameras()
                ortho._zoom_to_level()
                return ov.camera(ortho.views["XY"].model)

            fitted = opened(None).zoom                       # Auto
            voxel = min(panel.image.levels[0].scale[-2:])    # y, x (µm)
            cam = opened(0)
            assert abs(cam.zoom - 1 / voxel) < 1e-9 and cam.zoom > fitted
            for name in ov.VIEWS_2D:                         # one zoom
                assert ov.camera(ortho.views[name].model).zoom == cam.zoom
            centre = [float(np.mean(ortho.extent(a))) for a in ("y", "x")]
            assert np.allclose(tuple(cam.center)[-2:], centre)
            # napari's rule then picks level 0 for the XY view
            pixel = 1 / cam.zoom
            levels = ov.pyramid_levels(ortho.region.n_levels, 0, False)
            assert ov.level_for_pixel(panel.image, levels, ["y", "x"],
                                      pixel) == 0
            # a coarse level at which the image fits anyway: no zoom-in
            coarse = ortho.region.n_levels - 1
            assert opened(coarse).zoom == fitted
            # changing the resolution later keeps the zoom
            opened(0)
            before = ov.camera(ortho.views["XY"].model).zoom
            ortho.set_2d_level(1, False)
            qtbot.wait(300)
            assert ov.camera(ortho.views["XY"].model).zoom == before
        finally:
            viewer.close()
            qtbot.wait(300)


def test_side_views_resolution(tool_window, qtbot, monkeypatch):
    """(0.24.0, the user's wish) The XZ and YZ views have their own
    resolution list. Like XY (the default) gives them only the level XY
    shows, and they follow when XY shows another level (zoom); Auto and a
    level of their own work as XY's list. Both lists show each level's
    voxel size z × y × x. "What to load" keeps the window's choice and
    counts it in its estimate; a "No" to the large-read question puts the
    list back; a large projection's coarser level is set in both lists."""
    from volume_cropper import crop_gui
    from volume_cropper import ortho_views as ov
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            n = ortho.region.n_levels
            assert n >= 3
            xy, xz, yz = (ortho.views[name] for name in ov.VIEWS_2D)

            def built(view):
                return view.channel_layers[0].vc_levels

            # Like XY at first: XZ and YZ hold only XY's level
            assert ortho.side_level == ov.LIKE_XY
            assert panel.side_combo.currentIndex() == 0
            assert not panel.side_exact_check.isEnabled()
            shown = ortho._levels_shown["XY"]
            assert built(xz) == built(yz) == (shown,)
            assert panel.side_combo.itemText(0) == f"Like XY (level {shown})"
            # the voxel sizes, z × y × x, in both lists
            scale = panel.image.levels[1].scale
            text = f"level 1 ({scale[-3]:.3g} × {scale[-2]:.3g} × " \
                f"{scale[-1]:.3g} µm)"
            assert panel.level_combo.itemText(2) == text
            assert panel.side_combo.itemText(3) == text
            # XY shows another level, as napari reports it after a zoom
            # (the test windows are hidden and never drawn, so napari picks
            # no level from the zoom here; the visible check zooms for
            # real): the side views follow a moment later
            layer = xy.channel_layers[0]
            other = n - 1 if shown != n - 1 else 0
            layer._data_level = layer.vc_levels.index(other)
            ortho._on_level_shown(xy)
            qtbot.waitUntil(lambda: built(xz) == built(yz) == (other,),
                            timeout=3000)
            assert panel.side_combo.itemText(0) == f"Like XY (level {other})"
            # Auto: all levels, napari picks from the zoom
            panel.side_combo.setCurrentIndex(1)
            panel._on_side_level()               # as the list's "activated"
            qtbot.wait(200)
            assert ortho.side_level is None
            assert built(xz) == built(yz) == tuple(range(n))
            # a level of their own, then exactly that level
            panel.side_combo.setCurrentIndex(1 + 2)          # level 1
            panel._on_side_level()
            assert panel.side_exact_check.isEnabled()
            assert built(xz) == tuple(range(1, n))
            panel.side_exact_check.setChecked(True)          # (its handler)
            qtbot.wait(200)
            assert (ortho.side_level, ortho.side_exact) == (1, True)
            assert built(xz) == built(yz) == (1,)
            assert built(xy) == tuple(range(n))              # XY untouched
            # "No" to the large-read question: the list goes back
            monkeypatch.setattr(crop_gui, "LARGE_PLANE_READ", 0)
            monkeypatch.setattr(crop_gui, "_confirm", lambda *a: False)
            panel.side_combo.setCurrentIndex(0 + 2)          # level 0
            panel._on_side_level()
            assert panel.side_combo.currentIndex() == 1 + 2
            assert panel.side_exact_check.isChecked()
            assert (ortho.side_level, ortho.side_exact) == (1, True)
            monkeypatch.setattr(crop_gui, "_confirm", lambda *a: True)
            # XY's list with Like XY: the side views take its level too
            panel.side_combo.setCurrentIndex(0)
            panel._on_side_level()
            assert not panel.side_exact_check.isEnabled()
            panel.level_combo.setCurrentIndex(2 + 1)         # level 2
            panel.exact_check.setChecked(True)               # (its handler)
            qtbot.waitUntil(lambda: built(xz) == built(yz) == (2,),
                            timeout=3000)
            assert built(xy) == (2,)
            # "What to load" again: the side choice stays, and the
            # dialog's estimate is told it
            panel.side_combo.setCurrentIndex(1)              # Auto
            panel._on_side_level()
            told = []
            monkeypatch.setattr(crop_gui.LoadDialog, "exec",
                                lambda dialog: told.append(
                                    dialog.side_level) or 1)
            panel._change_what_to_load()
            qtbot.wait(300)
            assert told == [None] and ortho.side_level is None
            assert panel.side_combo.currentIndex() == 1
            # a large projection: "Use level k instead" sets XY's list and,
            # as it is not Like XY, the side list as well
            monkeypatch.setattr(crop_gui, "LARGE_PROJECTION_READ", 0)
            monkeypatch.setattr(crop_gui, "_ask_projection",
                                lambda parent, text, suggestion: n - 1)
            panel.level_combo.setCurrentIndex(0 + 1)         # XY level 0
            panel._on_level_2d()
            panel.side_combo.setCurrentIndex(_side_row(0))   # side level 0
            panel._on_side_level()
            panel.projection_combo.setCurrentIndex(
                panel.projection_combo.findData("max"))
            panel.through_combo.setCurrentIndex(
                panel.through_combo.findData("full"))
            panel._on_projection()
            qtbot.wait(200)
            assert (ortho.level_2d, ortho.side_level) == (n - 1, n - 1)
            assert panel.level_combo.currentData() == n - 1
            assert panel.side_combo.currentData() == n - 1
            assert panel._view_state["side"] == _side_row(n - 1)
        finally:
            viewer.close()
            qtbot.wait(300)


def _side_row(level: int) -> int:
    """The XZ/YZ list's row of a level (Like XY and Auto come first)."""
    return level + 2


def test_channels_part_and_auto_contrast(tool_window, qtbot):
    """(0.18.0, the user's wish) The Channels list: a row per channel whose
    tick box shows it in all views and whose menu sets its colour (and
    follows napari's); a click chooses the channel for Levels (and the
    other way round). Levels' auto-contrast: once, continuous (stopped by
    setting a limit by hand) and reset (the starting contrast, gamma 1)."""
    from volume_cropper import ortho_views as ov
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho, channels, levels = panel.ortho, panel.channels, \
                panel.levels
            xy = ortho.views["XY"].channel_layers
            assert channels.list.count() == 3 == len(panel.show_checks)
            # show / hide
            panel.show_checks[1].setChecked(False)
            qtbot.wait(200)
            assert not xy[1].visible and not ortho.display[1]["visible"]
            assert not ortho.views["XZ"].channel_layers[1].visible
            xy[1].visible = True                      # napari's eye icon
            qtbot.wait(200)
            assert panel.show_checks[1].isChecked()
            # colours
            combo = channels.colour_combos[0]
            own = ortho.display[0]["colormap"]
            combo.setCurrentIndex(combo.findData("magenta"))
            combo.activated.emit(combo.currentIndex())
            qtbot.wait(200)
            assert xy[0].colormap.name == "magenta"
            assert ortho.views["YZ"].channel_layers[0].colormap.name == \
                "magenta"
            combo.setCurrentIndex(combo.findData("own"))
            combo.activated.emit(combo.currentIndex())
            qtbot.wait(200)
            assert np.allclose(xy[0].colormap.colors, own.colors)
            xy[2].colormap = "cyan"                    # napari's controls
            qtbot.wait(200)
            assert channels.colour_combos[2].currentData() == "cyan"
            # choosing the channel for Levels, both ways
            channels.list.setCurrentRow(2)
            qtbot.wait(200)
            assert levels.channel == 2
            assert levels.channel_name.text().startswith("2:")
            levels.channel_combo.setCurrentIndex(1)    # (napari's list)
            qtbot.wait(200)
            assert channels.list.currentRow() == 1

            # auto-contrast once: the range of what the XY view shows
            layer = xy[1]
            layer.contrast_limits = (0, 10)
            levels.auto_once.click()
            qtbot.wait(200)
            assert tuple(layer.contrast_limits) != (0.0, 10.0)
            raw = np.asarray(layer._slice.image.raw)
            assert np.allclose(layer.contrast_limits,
                               (raw.min(), raw.max())), layer.contrast_limits
            # continuous, stopped by a limit set by hand
            levels.auto_continuous.click()
            assert layer.auto_contrast
            levels.max_spin.setValue(2000)
            qtbot.wait(200)
            assert not layer.auto_contrast
            assert not levels.auto_continuous.isChecked()
            # reset: the starting contrast and gamma 1
            layer.gamma = 0.5
            layer.contrast_limits = (0, 50)
            levels.auto_reset.click()
            qtbot.wait(200)
            start = ov.channel_contrast(panel.image, 1, ortho.region)
            assert np.allclose(layer.contrast_limits, start)
            assert layer.gamma == 1.0
        finally:
            viewer.close()
            qtbot.wait(300)


def test_drawing_tool_buttons(tool_window, qtbot):
    """(0.18.0, the user's wish) The drawing tools under Crop regions set
    the tool in all 2D views and show the one in use (also when chosen by
    its key); Delete shape deletes the selected shape (a rectangle: its
    region)."""
    from volume_cropper import ortho_views as ov
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            panel.tool_buttons["add_polygon"].click()
            qtbot.wait(100)
            for name in ov.VIEWS_2D:
                assert str(ortho.views[name].shapes.mode) == "add_polygon"
            checked = [m for m, b in panel.tool_buttons.items()
                       if b.isChecked()]
            assert checked == ["add_polygon"], checked
            ortho.set_tool("select")                   # as its key would
            qtbot.wait(100)
            assert panel.tool_buttons["select"].isChecked()
            assert not panel.tool_buttons["add_polygon"].isChecked()
            # Delete shape: the region's rectangle selected in XY
            i = panel._new_box({"y": (5.0, 20.0), "x": (5.0, 20.0)})
            panel._refresh(select=i)
            qtbot.wait(200)
            xy = ortho.views["XY"]
            shape = xy.shape_boxes.index(i)
            xy.shapes.selected_data = {shape}
            ortho.delete_selected_shapes()
            qtbot.wait(200)
            assert panel.boxes == [], panel.boxes
        finally:
            viewer.close()
            qtbot.wait(300)


def test_region_rectangle_sits_on_the_drawn_line(tool_window, qtbot):
    """(0.24.0, the user's report: Select and Edit points showed a "weird
    invisible shape" inside a region) A region's editable rectangle is the
    region as cropped, where its solid line is; dragging one edge moves
    only that edge of the region as drawn; a rotation is undone."""
    from types import SimpleNamespace
    from napari.layers.base._base_constants import ActionType
    from volume_cropper import ortho_views as ov
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            i = panel._new_box({"y": (5.3, 20.1), "x": (5.3, 20.1)})
            panel._refresh(select=i)
            qtbot.wait(200)
            xy = ortho.views["XY"]
            k = xy.shape_boxes.index(i)
            cropped = ortho.box_ranges[i]
            drawn = dict(panel.boxes[i].ranges)
            assert cropped["x"] != drawn["x"]      # rounded outward here
            corners = np.asarray(xy.shapes.data[k], dtype=float)[:, -2:]
            assert np.allclose(corners, ov.rectangle(cropped, ("y", "x")))

            def edit(new_corners):
                shapes = list(xy.shapes.data)
                shapes[k] = new_corners
                ortho._syncing["shapes"] = True
                xy.shapes.data = shapes
                ortho._syncing["shapes"] = False
                ortho._on_shapes(xy, SimpleNamespace(
                    action=ActionType.CHANGED, data_indices=(k,)))
                qtbot.wait(300)

            # the right edge 3 um further right: only x's stop moves
            moved = corners.copy()
            moved[moved[:, 1] == moved[:, 1].max(), 1] += 3.0
            edit(moved)
            box = panel.boxes[i]
            assert box.ranges["y"] == drawn["y"]
            assert box.ranges["x"][0] == drawn["x"][0]
            assert abs(box.ranges["x"][1] - (drawn["x"][1] + 3.0)) < 1e-9
            # turned by 20 degrees: nothing changes, the rectangle is back
            before = dict(box.ranges)
            k = xy.shape_boxes.index(i)
            corners = np.asarray(xy.shapes.data[k], dtype=float)[:, -2:]
            centre = corners.mean(axis=0)
            a = np.radians(20)
            turn = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
            edit((corners - centre) @ turn.T + centre)
            assert panel.boxes[i].ranges == before
            k = xy.shape_boxes.index(i)
            assert ov.is_axis_aligned(xy.shapes.data[k])
        finally:
            viewer.close()
            qtbot.wait(300)


def test_unused_shape_tools_do_nothing(tool_window, qtbot):
    """(0.24.0, the user's report: "7 moves a weird box, L adds a line",
    and the status bar listed keys that did nothing useful) On the "crop
    regions" layers the keys of napari's unused shape tools do nothing, a
    tool chosen another way is switched back, the status bar shows the
    tool's own key list at its right (and, the user's wish, the position
    under the mouse over XZ too), and a corner added to a region's
    rectangle (napari then makes it a polygon) is undone."""
    from napari.layers.base._base_constants import ActionType
    from napari.layers.shapes._shapes_models import Polygon
    from napari.settings import get_settings
    from qtpy.QtCore import Qt
    from volume_cropper import ortho_views as ov
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            xy = ortho.views["XY"]
            i = panel._new_box({"y": (5.0, 20.0), "x": (5.0, 20.0)})
            panel._refresh(select=i)
            qtbot.wait(200)
            viewer.layers.selection.active = xy.shapes
            keys = viewer.window._qt_viewer._key_map_handler
            shortcuts = get_settings().shortcuts.shortcuts

            def press(key):
                keys.press_key(key)
                keys.release_key(key)
                qtbot.wait(50)

            # the keys still in use work: R picks the rectangle tool
            press(shortcuts["napari:activate_add_rectangle_mode"][0])
            assert xy.shapes.mode == "add_rectangle"
            # the unused ones do nothing (in all three 2D views)
            regions = len(panel.boxes)
            for action in ov.UNUSED_SHAPE_ACTIONS:
                for key in shortcuts[action]:
                    press(key)
                    for name in ov.VIEWS_2D:
                        assert ortho.views[name].shapes.mode == \
                            "add_rectangle", (action, name)
            assert len(panel.boxes) == regions      # Ctrl+V pasted nothing
            # the same through the window's real key path (Qt, then vispy,
            # then napari's on_key_press), which press_key above skips: there
            # napari 0.9.2 failed on EVERY key press while a key was bound
            # to "..." (Ellipsis), and the window closed (found by the
            # visible check, 2026-12-03)
            canvas = viewer.window._qt_viewer.canvas.native
            ellipse_keys = [str(k) for k in
                            shortcuts["napari:activate_add_ellipse_mode"]]
            assert "E" in ellipse_keys
            qtbot.keyClick(canvas, Qt.Key.Key_E)                 # blocked
            qtbot.keyClick(canvas, Qt.Key.Key_V,                 # blocked
                           Qt.KeyboardModifier.ControlModifier)
            qtbot.wait(50)
            assert xy.shapes.mode == "add_rectangle"
            assert len(panel.boxes) == regions
            qtbot.keyClick(canvas, Qt.Key.Key_S)                 # works
            qtbot.wait(50)
            assert xy.shapes.mode == "select"
            qtbot.keyClick(canvas, Qt.Key.Key_R)                 # works
            qtbot.wait(50)
            assert xy.shapes.mode == "add_rectangle"
            # a tool chosen in napari's own controls is switched back
            xy.shapes.mode = "add_line"
            assert xy.shapes.mode == "add_rectangle"
            press(shortcuts["napari:activate_select_mode"][0])
            assert xy.shapes.mode == "select"
            xy.shapes.mode = "transform"
            assert all(ortho.views[name].shapes.mode == "select"
                       for name in ov.VIEWS_2D)
            # the status bar: the tool's keys at its right, always;
            # napari's own key list empty
            bar = viewer.window._qt_window.statusBar()
            assert ortho.keys_label.text() == ov.TOOL_HELP
            assert ortho.keys_label.parent() is bar
            assert xy.shapes.help == "" and viewer.help == ""
            # a corner added to the region's rectangle, as napari's
            # "insert vertex" tool does it: the region stays as it was
            before = dict(panel.boxes[i].ranges)
            k = xy.shape_boxes.index(i)
            layer = xy.shapes
            corners = layer._data_view.shapes[k].data
            extra = (corners[0] + corners[1]) / 2 + np.array([0.0, -2.0])
            with layer.events.set_data.blocker():
                layer._data_view.edit(k, np.insert(corners, 1, extra, axis=0),
                                      new_type=Polygon)
            layer.events.data(value=layer.data, action=ActionType.CHANGED,
                              data_indices=(k,), vertex_indices=((1,),))
            qtbot.wait(300)
            assert panel.boxes[i].ranges == before
            k = xy.shape_boxes.index(i)
            assert xy.shapes.shape_type[k] == "rectangle"
            assert len(xy.shapes.data[k]) == 4
        finally:
            viewer.close()
            qtbot.wait(300)


def test_status_bar_positions_and_values(tool_window, qtbot):
    """(0.24.0, the user's choice) With the mouse over XY, XZ or YZ, the
    status bar shows all three positions (the unit once, at the end) and
    each shown channel's value there, read from the level the view shows,
    named when it is not level 0. The values are checked against the
    file. napari's own XY status (which reads the active layer only) must
    not replace the tool's."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            image = panel.image
            labels = image.channel_labels or ["image"]

            def check(name, want_level, shown=None):
                """Point at the middle of a view; returns the status text.
                shown = the channels expected in it (default: all)."""
                view = ortho.views[name]
                model = view.model
                viewer.status = "Ready"
                model.mouse_over_canvas = True
                # (a move away first: pointing at the same spot as before
                # sends no event, and the status is updated on moves only)
                model.cursor.position = (0.0,) * len(model.dims.point)
                model.cursor.position = tuple(model.dims.point)
                qtbot.wait(300)      # (napari's thread would answer by then)
                assert isinstance(viewer.status, dict), (name, viewer.status)
                text = viewer.status["coordinates"]
                assert text == ortho.status_text(view), (name, text)
                assert all(f"{axis} " in text for axis in "zyx"), text
                assert text.count(" µm") == 1, text       # once, at the end
                channels = range(len(labels)) if shown is None else shown
                layer = view.channel_layers[channels[0]]
                level = layer.vc_levels[layer.data_level]
                assert level == want_level, (name, level)
                # the voxel under the mouse, from the file at that level
                where = dict(zip(view.order, model.cursor.position))
                lv = image.levels[level]
                for c in channels:
                    label = labels[c]
                    index = tuple(
                        c if axis == "c" else
                        int(round((where[axis] - lv.translation[i])
                                  / lv.scale[i]))
                        for i, axis in enumerate(image.axis_names))
                    expected = int(np.asarray(lv.array[index]))
                    assert f"{label} {expected}" in text, (text, expected)
                assert text.endswith(f" (level {level})") == (level != 0), \
                    text
                model.mouse_over_canvas = False
                return text

            for name in ("XZ", "YZ", "XY"):
                text = check(name, 0)
                assert " · " in text and "(level" not in text
            ortho.set_2d_level(1, False)
            qtbot.wait(300)
            for name in ("XZ", "XY"):
                check(name, 1)
            # a hidden channel is left out
            ortho.set_channel_visible(0, False)
            qtbot.wait(300)
            text = check("XY", 1, shown=[1, 2])
            assert f"{labels[0]} " not in text.split(" · ")[1], text
        finally:
            viewer.close()
            qtbot.wait(300)


def test_projection_waits_for_a_depth(tool_window, qtbot):
    """(0.24.0, the user's wish) Max or Mean projects nothing until a depth
    is chosen ("choose depth…" first in the list); switching Max and Mean
    keeps the depth; No projection resets it; picking "choose depth…"
    again during a projection goes back to slices."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            ortho = panel.ortho
            mode, depth = panel.projection_combo, panel.through_combo

            def choose(combo, data):
                combo.setCurrentIndex(combo.findData(data))
                panel._on_projection()        # as the list's "activated"
                qtbot.wait(100)

            assert depth.currentIndex() == 0 and depth.currentData() is None
            assert depth.currentText() == "choose depth…"
            choose(mode, "max")
            assert ortho.projection == "none"            # nothing yet
            assert depth.isEnabled() and depth.currentIndex() == 0
            choose(depth, "full")
            assert (ortho.projection, ortho.project_through) == ("max", "full")
            choose(mode, "mean")                         # the depth stays
            assert (ortho.projection, ortho.project_through) == ("mean",
                                                                 "full")
            assert depth.currentData() == "full"
            choose(depth, None)                          # "choose depth…"
            assert ortho.projection == "none"
            choose(depth, "slab")
            assert (ortho.projection, ortho.project_through) == ("mean",
                                                                 "slab")
            choose(mode, "none")                         # depth reset
            assert ortho.projection == "none"
            assert depth.currentIndex() == 0 and not depth.isEnabled()
            choose(mode, "max")                          # waits again
            assert ortho.projection == "none"
        finally:
            viewer.close()
            qtbot.wait(300)


def test_rounded_calibration_counts_as_the_files(tool_window, qtbot):
    """(0.24.1, the user's CZI time-lapse of 2026-12-04) What to load
    shows the calibration with 6 decimals: a frame interval of 0.0981002 s
    as 0.098100, a pixel of 0.1083333 µm as 0.108333. Left as they are,
    they are the file's own values, not "entered" (until 0.24.0 the
    rounding alone counted as entered, and the crop got the rounded
    value); a real change still counts. The Image part then says what was
    entered in words, "1 smaller copy" (not "copies"), and names the
    crops' file type."""
    import tifffile

    from volume_cropper import file_images as fi
    from volume_cropper.load_dialog import FileLoadDialog
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lapse.tif"
        tifffile.imwrite(path, np.zeros((5, 300, 300), np.uint16),
                         imagej=True,
                         resolution=(1 / 0.1083333, 1 / 0.1083333),
                         metadata={"axes": "TYX", "unit": "um",
                                   "finterval": 0.0981002})
        reader = fi.open_file(path)
        try:
            dialog = FileLoadDialog(reader, fi.FileChoice())
            qtbot.addWidget(dialog)
            assert dialog.interval_spin.value() == 0.0981     # (rounded)
            choice = dialog.choice()
            assert choice.interval is None, choice        # the file's
            assert choice.voxel is None, choice
            dialog.interval_spin.setValue(0.2)            # real changes
            dialog.voxel_spins["x"].setValue(0.108)
            choice = dialog.choice()
            assert choice.interval == 0.2
            assert choice.voxel == {"x": 0.108}
        finally:
            reader.close()
        viewer, panel = tool_window()
        try:
            panel.open_image(path, file_choice=fi.FileChoice())
            qtbot.wait(300)
            # the file's value, not the field's rounded 0.108333 (a TIFF
            # keeps it as a fraction: equal to about 10 decimals)
            assert abs(panel.image.levels[0].scale[-1] - 0.1083333) < 1e-9
            text = panel.image_info.text()
            assert "entered" not in text, text
            assert "(+ 1 smaller copy for the views)" in text, text
            assert "Crops are saved as TIFF files (.tif)." in text, text
            panel.open_image(path, file_choice=fi.FileChoice(
                voxel={"x": 0.2, "y": 0.2}, interval=2.0))
            qtbot.wait(300)
            assert ("voxel size x, y and time interval as entered in What "
                    "to load") in panel.image_info.text()
        finally:
            viewer.close()
            qtbot.wait(300)


def test_region_shapes_asked_for_again_meanwhile(tool_window, qtbot):
    """(0.24.1, the user's console error of 2026-12-04 with the
    Autocropper) A rebuild of a view's region shapes that is asked for
    while that view's shapes are being rebuilt (here from napari's data
    event once the layer is emptied, which fits the user's traceback)
    waits and runs right after: every view ends with one shape and one name per
    region. Until 0.24.0 the layer got 4 shapes for 2 regions, and napari
    raised "Length of values (2) does not match length of index (4)"."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            panel._add_box()
            panel._add_box()
            qtbot.wait(300)
            ortho = panel.ortho
            view = ortho.views["YZ"]
            asked = []

            def ask_again(event):
                # once, when napari has emptied the layer ("removed"; in
                # the user's traceback the inner call came then: it filled
                # the empty layer, and the outer call added its shapes too)
                action = getattr(getattr(event, "action", None), "value",
                                 None)
                if action == "removed" and not asked:
                    asked.append(True)
                    ortho._sync_shapes(view)

            view.shapes.events.data.connect(ask_again)
            try:
                panel._refresh(select=0)
                qtbot.wait(300)
            finally:
                view.shapes.events.data.disconnect(ask_again)
            assert asked
            for name in ("XY", "XZ", "YZ"):
                shown = ortho.views[name]
                assert len(shown.shape_boxes) == 2, name
                assert len(shown.shapes.data) == 2, name
                assert list(shown.shapes.features["name"]) == [
                    ortho._shape_label(i, shown.plane, key) for i, key in
                    zip(shown.shape_boxes, shown.shape_keys)], name
        finally:
            viewer.close()
            qtbot.wait(300)


def test_views_hidden_by_focus_read_nothing(tool_window, qtbot):
    """(0.24.1, the user's report of 2026-12-09: switching a channel back
    on took more than 10 s with XY focused, on a large 4-channel image on
    the group drive.) While Focus shows XY alone, the XZ, YZ and 3D views'
    channel layers stay switched off in napari, so switching channels
    makes napari load data only for XY; Show all switches the other views'
    layers back on, for the channels that are on. Until 0.24.0 the hidden
    views loaded their whole planes again each time."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)                    # 3 channels
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        try:
            panel.show_3d_check.setChecked(True)
            qtbot.wait(300)
            ortho = panel.ortho
            followers = ("XZ", "YZ", "3D")
            assert all(layer.visible for name in followers
                       for layer in ortho.views[name].channel_layers)
            ortho.set_focus("XY")
            qtbot.wait(100)
            for name in followers:
                assert not any(layer.visible for layer
                               in ortho.views[name].channel_layers), name
            # napari's set_data event: a layer loaded new data
            loaded = []
            for name in followers:
                for layer in ortho.views[name].channel_layers:
                    layer.events.set_data.connect(
                        lambda event, name=name: loaded.append(name))
            xy = ortho.views["XY"].channel_layers
            xy_loaded = []
            xy[1].events.set_data.connect(
                lambda event: xy_loaded.append(1))
            ortho.set_channel_visible(1, False)
            ortho.set_channel_visible(2, False)
            ortho.set_channel_visible(1, True)
            qtbot.wait(300)
            assert loaded == []                  # the hidden views: nothing
            assert xy_loaded                     # XY loaded channel 1 again
            assert [layer.visible for layer in xy] == [True, True, False]
            assert [d["visible"] for d in ortho.display] == [True, True,
                                                             False]
            ortho.set_focus(None)                # Show all
            qtbot.wait(300)
            for name in followers:
                assert [layer.visible for layer
                        in ortho.views[name].channel_layers] == [
                            True, True, False], name
            assert set(loaded) == set(followers)  # they load now
        finally:
            viewer.close()
            qtbot.wait(300)


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__]))
