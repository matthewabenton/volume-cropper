"""(0.25.0, the user's wishes of 2026-12-10) The memory line under the side
panel, and the Image part's "Opened:" line.

- The memory line is one line, "Memory used: ... (cache ...)", outside the
  panel's scroll area (so it stays in sight). (0.26.1, the user's wishes
  of 2026-12-15) The cache as a share of its size ("40 % full", "full",
  "empty"; napari's byte count holds the same memory several times), and
  no second line with the computer's free memory. "cache off" when
  napari's cache is switched off.
- *Free memory* empties napari's cache and then says how much was freed
  since, in place of the cache's share, which comes back after NOTE_S
  seconds.
- The Image part says "Opened: the whole image" (it said "Loaded:", which
  read as if all of the image were in memory), or the part opened, and
  that the views read only what they show.
"""
import re
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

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


LINE = re.compile(r"Memory used: (\d+\.\d [KMGT]?B|unknown) "
                  r"\(cache (off|empty|full|\d{1,2} % full)\)")


def test_memory_line_shows_numbers(tool_window):
    """One line (no computer's free memory since 0.26.1), below (not
    inside) the panel's scroll area."""
    viewer, panel = tool_window()
    bar = panel.memory_bar
    text = bar.label.text()
    assert "\n" not in text and "Computer" not in text
    assert LINE.fullmatch(text), text
    # the panel scrolls inside a QScrollArea; the bar is its sibling
    scroll = panel.parentWidget()
    while scroll is not None and not isinstance(scroll, QScrollArea):
        scroll = scroll.parentWidget()
    assert scroll is not None
    assert bar.parentWidget() is scroll.parentWidget()
    assert bar.timer.isActive()


def test_memory_line_has_its_own_background(tool_window):
    """(0.26.1, the user's wish of 2026-12-16) The line sits on a strip of
    napari's lighter panel colour (the theme's "foreground"), so that it
    reads as separate from the panel; the strip is no taller than the line
    was without it."""
    from napari.utils.theme import get_theme
    viewer, panel = tool_window()
    bar = panel.memory_bar
    color = get_theme(viewer.theme).foreground.as_hex()
    assert color in bar.styleSheet()
    assert bar.testAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    # the colour is for the strip only, not for the label and button
    assert bar.label.styleSheet() == bar.free_button.styleSheet() == ""
    # the same height with and without the colour
    coloured = bar.sizeHint().height()
    style = bar.styleSheet()
    bar.setStyleSheet("")
    plain = bar.sizeHint().height()
    bar.setStyleSheet(style)
    assert coloured == plain


def test_memory_line_cache_off(tool_window, monkeypatch):
    """With napari's cache switched off, the line says so."""
    from volume_cropper import memory_bar
    viewer, panel = tool_window()
    monkeypatch.setattr(memory_bar, "cache_enabled", lambda: False)
    panel.memory_bar.refresh()
    assert panel.memory_bar.label.text().endswith("(cache off)")


def test_cache_share(monkeypatch):
    """(0.26.1) How full the cache is, from napari's count and its size
    (a stand-in cache; no window needed). Rounded to whole percent, at
    least 1 % while anything is held, "full" from 99.5 %."""
    from volume_cropper import memory_bar
    monkeypatch.setattr(memory_bar, "cache_enabled", lambda: True)
    cases = [(0, "empty"), (1, "1 % full"), (400, "40 % full"),
             (994, "99 % full"), (995, "full"), (1000, "full"),
             (1200, "full")]
    for held, expected in cases:
        stand_in = SimpleNamespace(total_bytes=held, available_bytes=1000)
        monkeypatch.setattr(memory_bar, "napari_cache", lambda: stand_in)
        assert memory_bar.cache_fill() == expected, held
    assert memory_bar.used_text().endswith("(cache full)")
    assert memory_bar.used_text("freed 1.0 GB").endswith("(freed 1.0 GB)")
    monkeypatch.setattr(memory_bar, "cache_enabled", lambda: False)
    assert memory_bar.cache_fill() == "off"
    assert memory_bar.used_text().endswith("(cache off)")


def test_free_memory_empties_cache(tool_window, qtbot):
    """Free memory empties napari's cache and says how much was freed, in
    place of the cache's share, which returns after NOTE_S seconds."""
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
    text = bar.label.text()
    assert re.fullmatch(r"Memory used: .+ \(freed \d+\.\d [KMGT]?B\)", text), \
        text
    assert bar.freed() is not None and bar.freed() >= 0
    # the note goes after NOTE_S seconds (its end moved to now instead of
    # waiting: patching time.monotonic would change it for pytest-qt too)
    assert bar._note_until - time.monotonic() <= memory_bar.NOTE_S
    bar._note_until = time.monotonic()
    bar.refresh()
    text = bar.label.text()
    assert LINE.fullmatch(text), text
    if memory_bar.cache_enabled():          # emptied by the click
        assert text.endswith("(cache empty)")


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
