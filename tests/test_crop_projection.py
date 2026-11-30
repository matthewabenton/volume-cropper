"""Tests for the crop preview's projection (0.18.0): crop_projection.py and
the 2D views' layers that show it (hidden windows).

Run with ``python -m pytest tests/test_crop_projection.py`` (or this file alone).
They check that:
- the projection is the crop's own: projecting a real crop of a region with
  an outline (written to disk by crop_box and read back) along each axis
  gives exactly the same image, for the maximum and the mean projection;
- a large region is read at a coarser level (at most MAX_VOXELS voxels per
  channel), and the projection then has that level's size;
- in the window, with the preview on and a maximum projection, each 2D view
  shows the selected region's projection (one layer per channel shown,
  over the preview's black, at the region's place, in the channel's
  colours), which follows the contrast, a channel switched off or on,
  an outline edit, and goes away without the projection or the preview.
"""

from pathlib import Path

import tempfile

import numpy as np

from volume_cropper import crop_projection as cp
from volume_cropper import ortho_views as ov
from volume_cropper import core as vc
from test_volume_cropper import make_test_image

RANGES = {"z": (10.0, 30.0), "y": (5.0, 15.0), "x": (2.0, 12.0)}
TRIANGLE = {("y", "x"): [(5.0, 2.0), (15.0, 2.0), (15.0, 12.0)]}


def _projection_settled(ortho) -> bool:
    """True once the preview's projection is computed and shown for the
    region and channels as they are now, or hidden when not wanted: its
    pause before computing is over and no background job is running."""
    return (ortho._crop_job is None and not ortho._crop_timer.isActive()
            and (ortho._crop_key is None
                 or (ortho._crop_shown == ortho._crop_key
                     and not ortho._crop_channels_missing())))


def test_projection_is_the_crops_own():
    with tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        image = vc.open_image(Path(tmp) / "src.zarr")
        region = ov.loaded_region(image)
        box = vc.CropBox("outlined", dict(RANGES), outlines=TRIANGLE)
        ranges = vc.plan_crop(image, box).snapped_ranges
        crop = vc.open_image(vc.crop_box(image, box, Path(tmp) / "out").path)
        for mode in ("max", "mean"):
            result = cp.crop_projection(image, region, [0, 2], None, ranges,
                                        box, mode)
            assert result.level == 0 and result.axes == ["z", "y", "x"]
            data = np.asarray(crop.levels[0].array)     # c, z, y, x
            for k in (0, 2):
                for i, depth in enumerate(result.axes):
                    if mode == "max":
                        expected = data[k].max(axis=i)
                    else:
                        expected = data[k].mean(axis=i)
                    got = result.planes[(k, depth)]
                    assert got.shape == expected.shape, (got.shape, depth)
                    assert np.allclose(got, expected, rtol=1e-6), (mode, k,
                                                                   depth)
            # the voxels the triangle sets to 0 are 0 in the crop: some of
            # its projection along z is 0 (the half outside the triangle)
            assert (result.planes[(0, "z")] == 0).mean() > 0.3
        # the region's place: its first voxel's centre and the voxel size
        lv0 = image.levels[0]
        assert result.scale == {"z": lv0.scale[1], "y": lv0.scale[2],
                                "x": lv0.scale[3]}
        for axis, (low, _high) in ranges.items():
            assert abs(result.first[axis] - low
                       - result.scale[axis] / 2) < 1e-9, axis
        # a 2D view's axes in its own order
        assert result.plane(0, "y", ("x", "z")).shape == \
            result.planes[(0, "y")].T.shape


def test_large_region_at_a_coarser_level():
    with tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        image = vc.open_image(Path(tmp) / "src.zarr")
        region = ov.loaded_region(image)
        box = vc.CropBox("all", {})
        ranges = vc.plan_crop(image, box).snapped_ranges
        result = cp.crop_projection(image, region, [1], None, ranges, box,
                                    max_voxels=50_000)
        assert result.level > 0
        n = int(np.prod(list(result.shape.values())))
        assert n <= 50_000, n
        lv = image.levels[result.level]
        assert result.planes[(1, "z")].shape == lv.array.shape[2:]
        try:
            cp.crop_projection(image, region, [0], None, ranges, box, "sum")
        except ValueError:
            pass
        else:
            raise AssertionError("an unknown mode was accepted")


def test_preview_projection_in_window(tool_window, qtbot):
    from volume_cropper.load_dialog import LoadChoice
    with tempfile.TemporaryDirectory() as tmp:
        make_test_image(Path(tmp) / "src.zarr")
        viewer, panel = tool_window()
        try:
            panel.open_image(Path(tmp) / "src.zarr", choice=LoadChoice())
            qtbot.wait(300)
            ortho = panel.ortho
            active = {name: ortho.views[name].model.layers.selection.active
                      for name in ov.VIEWS_2D}
            i = panel._new_box(dict(RANGES))
            panel.boxes[i].outlines = vc.normalize_outlines(TRIANGLE)
            panel._refresh(select=i)
            ortho.set_projection("max", "full")
            ortho.set_preview(True)
            qtbot.waitUntil(lambda: _projection_settled(ortho), timeout=30_000)
            ranges = ortho.box_ranges[i]
            expected = cp.crop_projection(
                panel.image, ortho.region, [0, 1, 2], None, ranges,
                ortho.boxes[i], "max")
            shown = [k for k, d in enumerate(ortho.display)
                     if d["visible"]]
            assert shown, ortho.display
            for name in ov.VIEWS_2D:
                view = ortho.views[name]
                depth = view.order[-3]
                layers = view.model.layers
                black = layers.index(view.preview_outside)
                for k in shown:
                    layer = view.crop_projection_layers[k]
                    assert layer.visible, (name, k)
                    assert layers.index(layer) > black, name
                    want = expected.plane(k, depth, view.plane)
                    assert np.array_equal(np.asarray(layer.data), want), \
                        (name, k)
                    v, h = view.plane
                    assert tuple(layer.translate) == (expected.first[v],
                                                      expected.first[h])
                    assert layer.blending == "additive"
            assert "level 0" in panel.preview_info.text(), \
                panel.preview_info.text()
            # the regions' layer stays the active one (for drawing)
            for name in ov.VIEWS_2D:
                selection = ortho.views[name].model.layers.selection
                assert selection.active is active[name], name
                assert active[name] is ortho.views[name].shapes, name
            assert panel.preview_info.isVisibleTo(panel)

            # the contrast follows the channel
            xy = ortho.views["XY"].channel_layers
            k = shown[0]
            xy[k].contrast_limits = (100, 2000)
            qtbot.wait(100)
            for name in ov.VIEWS_2D:
                layer = ortho.views[name].crop_projection_layers[k]
                assert tuple(layer.contrast_limits) == (100, 2000), name
            # a channel switched off: its layer goes; on again: comes back
            ortho.set_channel_visible(k, False)
            qtbot.waitUntil(lambda: _projection_settled(ortho), timeout=30_000)
            assert not ortho.views["XY"].crop_projection_layers[k].visible
            ortho.set_channel_visible(k, True)
            qtbot.waitUntil(lambda: _projection_settled(ortho), timeout=30_000)
            assert ortho.views["XY"].crop_projection_layers[k].visible

            # an outline edit: the projection follows (no triangle: the
            # whole box)
            panel.boxes[i].outlines = {}
            panel._refresh(select=i)
            qtbot.waitUntil(lambda: _projection_settled(ortho), timeout=30_000)
            plain = cp.crop_projection(
                panel.image, ortho.region, [k], None, ortho.box_ranges[i],
                ortho.boxes[i], "max")
            layer = ortho.views["XY"].crop_projection_layers[k]
            assert np.array_equal(np.asarray(layer.data),
                                  plain.plane(k, "z", ("y", "x")))

            # no projection, or no preview: hidden
            ortho.set_projection("none", "full")
            qtbot.waitUntil(lambda: _projection_settled(ortho), timeout=30_000)
            assert not any(layer.visible for view in ortho.views.values()
                           for layer in view.crop_projection_layers.values())
            assert not panel.preview_info.isVisibleTo(panel)
            ortho.set_projection("max", "full")
            qtbot.waitUntil(lambda: _projection_settled(ortho), timeout=30_000)
            assert ortho.views["XY"].crop_projection_layers[k].visible
            ortho.set_preview(False)
            qtbot.waitUntil(lambda: _projection_settled(ortho), timeout=30_000)
            assert not any(layer.visible for view in ortho.views.values()
                           for layer in view.crop_projection_layers.values())
        finally:
            viewer.close()
            qtbot.wait(300)


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__]))
