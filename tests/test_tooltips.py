"""(0.24.0, the user's wish: UI feedback item 12) Every tooltip of the
tool's own says what a control does in one or two sentences (and at most
200 characters: two long sentences are verbose too). Reasons, edge cases
and history belong in the user guide, not in tooltips.

The test opens a window with a time-lapse (so that the timepoint controls
are there too) and a crop region, the Settings,
"What to load" (OME-Zarr and file) dialogs, the two crop windows (0.24.0)
and the napari plugin's panel,
collects every tooltip of the tool's own widgets (also those of list and
combo box items, and the texts the tool shows as tooltips itself), and
fails on any with more than two sentences. napari's own widgets (inside
the XZ, YZ and 3D viewers) are left out.

To see all tooltips, set VC_TOOLTIP_DUMP to a file name before running
this test: the list is written there (one "where: text" per tooltip).
"""
import os
import re
import tempfile
from pathlib import Path

import numpy as np
import tifffile

from test_volume_cropper import make_test_image

MAX_SENTENCES = 2
MAX_CHARACTERS = 200

# A sentence ends at ".", "!" or "?" followed by a space (or the end).
# Abbreviations and numbers ("e.g.", "1.5") do not end one.
_ABBREVIATIONS = ("e.g.", "i.e.", "etc.", "vs.", "approx.", "no.")
_END = re.compile(r"[.!?](?=\s|$)")


def sentences(text: str) -> int:
    """The number of sentences in a tooltip. A line break also ends one
    (tooltips listing keys or values, one per line, count each line)."""
    count = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        for abbreviation in _ABBREVIATIONS:
            line = line.replace(abbreviation, "")
        ends = len(_END.findall(line))
        # a line without a full stop is still one sentence
        count += ends + (0 if line.rstrip().endswith((".", "!", "?"))
                         else 1)
    return count


def test_sentences():
    """The counter itself."""
    assert sentences("") == 0
    assert sentences("Saves the crops.") == 1
    assert sentences("Saves the crops. Asks first.") == 2
    assert sentences("Shows level 1.5 (e.g. for 3D)") == 1
    assert sentences("lower limit 12: drag to change") == 1
    assert sentences("One.\nTwo\nThree.") == 3


def _where(widget) -> str:
    """A readable name for a widget: its text, or its class and the
    title of the group it is in."""
    for attr in ("text", "title", "windowTitle"):
        text = getattr(widget, attr, None)
        if callable(text):
            text = text()
            if text:
                return f"{type(widget).__name__} '{text}'"
    parent = widget.parentWidget()
    while parent is not None:
        title = getattr(parent, "title", None)
        if callable(title) and title():
            return f"{type(widget).__name__} in '{title()}'"
        parent = parent.parentWidget()
    return type(widget).__name__


def _inside_napari_viewer(widget) -> bool:
    from napari._qt.qt_viewer import QtViewer
    parent = widget
    while parent is not None:
        if isinstance(parent, QtViewer):
            return True
        parent = parent.parentWidget()
    return False


def _tooltips(root, skip_napari=False) -> list[tuple[str, str]]:
    """(where, text) for every tooltip in a widget and its children: the
    widgets', and those of combo box, list and tree items."""
    from qtpy.QtCore import Qt
    from qtpy.QtWidgets import (QComboBox, QListWidget, QTreeWidget,
                                QWidget)
    found = []
    for widget in [root, *root.findChildren(QWidget)]:
        if skip_napari and _inside_napari_viewer(widget):
            continue
        if widget.toolTip():
            found.append((_where(widget), widget.toolTip()))
        if isinstance(widget, QComboBox):
            for i in range(widget.count()):
                tip = widget.itemData(i, Qt.ItemDataRole.ToolTipRole)
                if tip:
                    found.append((f"{_where(widget)} item "
                                  f"'{widget.itemText(i)}'", tip))
        elif isinstance(widget, QListWidget):
            for i in range(widget.count()):
                item = widget.item(i)
                if item.toolTip():
                    found.append((f"list item '{item.text()}'",
                                  item.toolTip()))
        elif isinstance(widget, QTreeWidget):
            items = [widget.topLevelItem(i)
                     for i in range(widget.topLevelItemCount())]
            while items:
                item = items.pop()
                items += [item.child(i) for i in range(item.childCount())]
                for column in range(widget.columnCount()):
                    if item.toolTip(column):
                        found.append((f"tree item '{item.text(0)}'",
                                      item.toolTip(column)))
    return found


def test_tooltips_are_short(tool_window, qtbot):
    from volume_cropper import crop_gui, file_images as fi
    from volume_cropper import levels_panel
    from volume_cropper import ortho_views as ov
    from volume_cropper.load_dialog import (FileLoadDialog, LoadChoice,
                                            LoadDialog)
    from napari_volume_cropper._widget import VolumeCropperPanel
    found = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lapse.zarr"
        make_test_image(path, shape0=(9, 2, 10, 40, 40),
                        factors=[(1, 1, 1, 1, 1), (1, 1, 1, 2, 2)],
                        axes="tczyx", scale0=(30.0, 1.0, 2.0, 0.5, 0.5))
        viewer, panel = tool_window()
        try:
            panel.open_image(path, choice=LoadChoice())
            qtbot.wait(300)
            i = panel._new_box({"y": (5.0, 20.0), "x": (5.0, 20.0)})
            panel._refresh(select=i)
            qtbot.wait(300)
            # the panel (with Channels, Levels, the Autocropper ...), the
            # views' title bars and the status bar's key list
            found += _tooltips(panel)
            found += _tooltips(panel.ortho._outer, skip_napari=True)
            found.append(("status bar keys", ov.TOOL_HELP))
            found.append(("3D view", ov.TIP_3D))
            values = dict(value="12", label="channel 0", gamma=1.0)
            for line, tip in levels_panel.LINE_TIPS.items():
                found.append((f"Levels line {line}", tip.format(**values)))
            # the dialogs
            dialogs = [crop_gui.SettingsDialog(panel),
                       LoadDialog(panel.image, LoadChoice(),
                                  panel.ortho.canvas_sizes(),
                                  panel.boxes[i].ranges, parent=panel),
                       # (0.24.0) the two crop windows
                       crop_gui.CropWindow(panel, panel.crop_request("zarr")),
                       crop_gui.CropWindow(panel, panel.crop_request("tiff"),
                                           panel.tiff_level_items())]
            tiff = Path(tmp) / "stack.tif"
            tifffile.imwrite(tiff, np.zeros((5, 20, 30), np.uint16))
            reader = fi.open_file(tiff)
            try:
                dialogs.append(FileLoadDialog(reader, fi.FileChoice(),
                                              parent=panel))
                for dialog in dialogs:
                    found += [(f"{dialog.windowTitle()}: {where}", tip)
                              for where, tip in _tooltips(dialog)]
                    dialog.deleteLater()
            finally:
                reader.close()
            # the plugin's panel in napari's own window
            plugin = VolumeCropperPanel(viewer)
            found += [(f"plugin: {where}", tip)
                      for where, tip in _tooltips(plugin)]
            plugin.deleteLater()
        finally:
            viewer.close()
            qtbot.wait(300)
    dump = os.environ.get("VC_TOOLTIP_DUMP")
    if dump:
        Path(dump).write_text(
            "".join(f"{where}: {tip}\n\n" for where, tip in found),
            encoding="utf-8")
    assert len(found) > 50, len(found)       # (all were found)
    too_long = [f"{where} ({sentences(tip)} sentences, {len(tip)} "
                f"characters): {tip}" for where, tip in found
                if sentences(tip) > MAX_SENTENCES or len(tip) > MAX_CHARACTERS]
    assert not too_long, "\n\n".join(too_long)
