"""(0.25.0, the user's wishes of 2026-12-10) The memory line under the side
panel, and the Image part's "Opened:" line.

- The memory line shows two lines of numbers ("Memory used: ... (cache ...
  of ...)" and "Computer: ... of ... free"), sits outside the panel's
  scroll area (so it stays in sight), and says "cache off" when napari's
  cache is switched off.
- *Free memory* empties napari's cache and then says how much was freed since,
  in place of the second line, which comes back after NOTE_S seconds.
- The Image part says "Opened: the whole image" (it said "Loaded:", which
  read as if all of the image were in memory), or the part opened, and
  that the views read only what they show.
"""
import tempfile
import time
from pathlib import Path

import numpy as np
from qtpy.QtCore import Qt
from qtpy.QtWidgets import QScrollArea

from test_volume_cropper import make_test_image

SENTENCE = "The views read only the parts they show."


def _window_with_image(tool_window, qtbot, path, **choice):
    from volume_cropper.load_dialog import LoadChoice
    viewer, panel = tool_window()
    panel.open_image(path, choice=LoadChoice(**choice))
    qtbot.wait(300)
    return viewer, panel


def test_memory_line_shows_numbers(tool_window):
    """Two lines of numbers, below (not inside) the panel's scroll area."""
    viewer, panel = tool_window()
    bar = panel.memory_bar
    first, second = bar.label.text().split("\n")
    assert first.startswith("Memory used: ")
    assert "B (cache " in first or first.endswith("(cache off)")
    assert second.startswith("Computer: ") and second.endswith(" free")
    # the panel scrolls inside a QScrollArea; the bar is its sibling
    scroll = panel.parentWidget()
    while scroll is not None and not isinstance(scroll, QScrollArea):
        scroll = scroll.parentWidget()
    assert scroll is not None
    assert bar.parentWidget() is scroll.parentWidget()
    assert bar.timer.isActive()


def test_memory_line_cache_off(tool_window, monkeypatch):
    """With napari's cache switched off, the line says so."""
    from volume_cropper import memory_bar
    viewer, panel = tool_window()
    monkeypatch.setattr(memory_bar, "cache_enabled", lambda: False)
    panel.memory_bar.refresh()
    assert panel.memory_bar.label.text().split("\n")[0].endswith(
        "(cache off)")


def test_free_memory_empties_cache(tool_window, qtbot):
    """Free memory empties napari's cache and says how much was freed; the
    second line returns after NOTE_S seconds."""
    from volume_cropper import memory_bar
    viewer, panel = tool_window()
    bar = panel.memory_bar
    cache = memory_bar.napari_cache()
    data = np.ones(20_000_000, dtype=np.uint8)            # 20 MB
    cache.put("volume-cropper-test", data, cost=1.0)
    del data                     # only the cache holds it now
    assert cache.total_bytes > 0
    qtbot.mouseClick(bar.free_button, Qt.MouseButton.LeftButton)
    assert cache.total_bytes == 0
    first, second = bar.label.text().split("\n")
    assert second.startswith("Freed ")
    assert second.endswith("(the views keep what they show).")
    assert bar.freed() is not None and bar.freed() >= 0
    if memory_bar.cache_enabled():          # an empty cache: "0"
        assert "(cache 0 of " in first
    # the note goes after NOTE_S seconds (its end moved to now instead of
    # waiting: patching time.monotonic would change it for pytest-qt too)
    assert bar._note_until - time.monotonic() <= memory_bar.NOTE_S
    bar._note_until = time.monotonic()
    bar.refresh()
    assert bar.label.text().split("\n")[1].startswith("Computer: ")


def test_opened_line_whole_image(tool_window, qtbot):
    """The whole image opened: "Opened: the whole image.", not "Loaded"."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)
        viewer, panel = _window_with_image(tool_window, qtbot, path)
        text = panel._image_summary()
        assert f"Opened: the whole image. {SENTENCE}" in text
        assert "Loaded" not in text


def test_opened_line_part_of_image(tool_window, qtbot):
    """A part opened (z cut in What to load): that part is named."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "src.zarr"
        make_test_image(path)                  # z: 40 planes, 2 µm apart
        viewer, panel = _window_with_image(tool_window, qtbot, path,
                                           ranges={"z": (0.0, 40.0)})
        text = panel._image_summary()
        # (the range is given by the voxels' edges, e.g. "z -1–41 µm")
        line = next(t for t in text.split("\n") if t.startswith("Opened:"))
        assert line.startswith("Opened: z ") and line.endswith(SENTENCE)
        assert "the whole image" not in text
