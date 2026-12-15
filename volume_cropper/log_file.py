"""(0.26.0, the user's wish) A log file for problem reports.

Off at first. Switched on in Settings (Window tab, "Keep a log file"),
which lasts until switched off, or for one session by starting the window
with --log (``volume_cropper.bat --log``, ``bash volume_cropper.sh --log``).
The file is kept next to the settings, ``~/.volume_cropper/volume_cropper.log``
(on Windows ``C:\\Users\\<you>\\.volume_cropper\\volume_cropper.log``),
never in the tool folder, which is shared.

What goes in:
- a header per session: the tool's version, the command line, and the
  versions napari reports with ``napari --info`` (Python, Qt, OpenGL,
  screens, plugins ...);
- what the tool does: images opened (also where opening stopped), files
  dropped onto the window, crops started and finished;
- the message boxes and other dialogs shown (also napari's, e.g. its
  choice of a reader), and napari's error and warning pop-ups with their
  tracebacks (napari does not print these in the Terminal, unless its
  Preferences say so);
- every drop of files onto a window: onto which widget, and what, also
  when napari takes it and the tool does nothing; every layer napari
  reads from a file;
- everything printed in the Terminal;
- a crash inside napari or OpenGL (not a Python error): where it happened
  (Python's faulthandler writes it into the log instead of the Terminal).

The log names files and folders: look through it before attaching it to a
public problem report.

It grows by appending, one session after another. When it is larger than
MAX_BYTES as a session starts, it is renamed to volume_cropper.previous.log
(replacing an older one) and a new one begins, so it never grows without
end and the session before is still there.

How it works (Python's standard ``logging`` module): the tool's code writes
records to the logger named "volume_cropper" (``LOGGER.info(...)``); start()
gives that logger a file handler, and stop() takes it away again. Without a
handler the records go nowhere.
"""

from __future__ import annotations

import faulthandler
import logging
import os
import platform
import sys
from pathlib import Path

from qtpy.QtCore import QEvent, QObject, QTimer
from qtpy.QtWidgets import QApplication, QDialog, QMessageBox

from volume_cropper import settings

LOGGER = logging.getLogger("volume_cropper")
# A logger with no handler at all hands records of level WARNING and above
# to Python's "last resort" handler, which prints them in the Terminal. A
# NullHandler (the usual habit for a library) keeps the tool quiet while the
# log is off.
LOGGER.addHandler(logging.NullHandler())

MAX_BYTES = 5_000_000
FILE_NAME = "volume_cropper.log"
PREVIOUS_NAME = "volume_cropper.previous.log"

# The log's state in this program (one log per program, shared by all its
# windows): the file handler, the streams the Terminal tee replaced, the
# message-box watcher, and whether napari's system information is still
# to be written (it needs a running Qt application).
_state = {"handler": None, "path": None, "streams": None, "watcher": None,
          "info_pending": False}
_writing = {"busy": False}            # see _write_line


def default_path() -> Path:
    """Where the log is kept: next to the settings file (whose folder the
    environment variable VOLUME_CROPPER_SETTINGS can change, as the tests
    do)."""
    return settings.path().parent / FILE_NAME


def current_path() -> Path | None:
    """The file being written, or None while the log is off."""
    return _state["path"]


def is_on() -> bool:
    return _state["handler"] is not None


def start(path: Path | str | None = None) -> Path:
    """Switch the log on (default file: default_path()); returns its path.

    Does nothing more if it is already on (a second window, or --log and
    the setting together): the file in use stays."""
    if is_on():
        return _state["path"]
    path = Path(path) if path else default_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if path.stat().st_size > MAX_BYTES:
            # os.replace overwrites an older .previous.log (also on Windows)
            os.replace(path, path.with_name(PREVIOUS_NAME))
    except OSError:          # no log yet (or it can't be renamed): append
        pass
    handler = logging.FileHandler(path, mode="a", encoding="utf-8")
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S"))
    LOGGER.addHandler(handler)
    LOGGER.setLevel(logging.INFO)
    # The records stay in this logger: not also passed on to Python's root
    # logger, which napari or a notebook may print in the Terminal.
    LOGGER.propagate = False
    _state.update(handler=handler, path=path)
    _write_header()
    _copy_terminal()
    _watch_napari()
    # A crash in napari/OpenGL: written into the log (faulthandler writes
    # to one file only, and the Terminal keeps all Python output anyway).
    faulthandler.enable(file=handler.stream, all_threads=True)
    _state["info_pending"] = True
    window_ready()
    return path


def stop():
    """Switch the log off again (Settings, and the tests)."""
    handler = _state["handler"]
    if handler is None:
        return
    LOGGER.info("Log switched off.")
    _uncopy_terminal()
    _unwatch()
    faulthandler.disable()              # never into the closed file
    try:
        faulthandler.enable()           # back to the Terminal
    except Exception:    # (a stand-in for it without a file number: pytest)
        pass
    LOGGER.removeHandler(handler)
    handler.close()
    _state.update(handler=None, path=None, info_pending=False)


def window_ready():
    """Called when a window exists: napari's system information (it opens
    a small hidden OpenGL canvas, so it needs a Qt application) is written
    once per session, as soon as Qt is idle."""
    if not is_on() or QApplication.instance() is None:
        return                          # (the window calls again)
    _watch_message_boxes()
    if not _state["info_pending"]:
        return
    _state["info_pending"] = False
    QTimer.singleShot(0, _write_system_info)


# --- what is written ---------------------------------------------------------

def _write_header():
    from volume_cropper import core as vc
    LOGGER.info("=" * 60)
    LOGGER.info("Volume Cropper %s, log started (file: %s)",
                vc.__version__, _state["path"])
    LOGGER.info("Command line: %s", " ".join(sys.argv))
    LOGGER.info("Python %s on %s (%s)", platform.python_version(),
                platform.platform(), platform.machine())


def _write_system_info():
    """What ``napari --info`` prints (napari's own summary), as plain
    text."""
    if not is_on():
        return
    try:
        from napari.utils.info import sys_info
        text = sys_info(as_html=False)
    except Exception as err:            # never let the log break the tool
        text = f"(napari's system information failed: {err!r})"
    LOGGER.info("System information (napari --info):\n%s", text.strip())


def note(message: str, *args):
    """A line from the tool (what it does), if the log is on."""
    LOGGER.info(message, *args)


def _log_notification(notification):
    """napari's pop-ups (errors with their traceback, warnings, notes)."""
    severity = str(getattr(notification, "severity", "info")).lower()
    as_text = getattr(notification, "as_text", None)
    try:
        text = as_text() if callable(as_text) else str(notification)
    except Exception:
        text = str(getattr(notification, "message", notification))
    level = {"error": logging.ERROR,
             "warning": logging.WARNING}.get(severity, logging.INFO)
    LOGGER.log(level, "napari pop-up (%s): %s", severity, text)


# --- the Terminal's output, copied into the log ------------------------------

class _Tee:
    """Stands in for sys.stdout or sys.stderr: passes the text on to the
    Terminal as before, and writes each complete line into the log too.
    Anything else (isatty, fileno, encoding ...) is the real stream's."""

    def __init__(self, stream, name: str):
        self.stream = stream
        self.name = name
        self._line = ""

    def write(self, text):
        if self.stream is not None:
            self.stream.write(text)
        self._line += text
        *lines, self._line = self._line.split("\n")
        for line in lines:
            if line.strip():
                _write_line(f"[{self.name}] {line}")
        return len(text)

    def flush(self):
        if self.stream is not None:
            self.stream.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


def _write_line(text: str):
    """One Terminal line into the log. If writing it fails, logging
    reports that on sys.stderr, which is the tee again: the flag stops that
    loop."""
    if _writing["busy"]:
        return
    _writing["busy"] = True
    try:
        LOGGER.info("%s", text)
    finally:
        _writing["busy"] = False


def _copy_terminal():
    _state["streams"] = (sys.stdout, sys.stderr)
    sys.stdout = _Tee(sys.stdout, "terminal")
    sys.stderr = _Tee(sys.stderr, "terminal, errors")


def _uncopy_terminal():
    streams = _state["streams"]
    if streams is None:
        return
    # only if nothing else has replaced them since (pytest does, per test)
    if isinstance(sys.stdout, _Tee):
        sys.stdout = streams[0]
    if isinstance(sys.stderr, _Tee):
        sys.stderr = streams[1]
    _state["streams"] = None


# --- message boxes and napari's pop-ups --------------------------------------

def _watch_napari():
    try:
        from napari.utils.notifications import notification_manager
        notification_manager.notification_ready.connect(_log_notification)
    except Exception:
        pass


def _watch_message_boxes():
    """(Needs the Qt application, so also called by window_ready.)"""
    app = QApplication.instance()
    if app is not None and _state["watcher"] is None:
        _state["watcher"] = _MessageWatcher()
        app.installEventFilter(_state["watcher"])


def _unwatch():
    try:
        from napari.utils.notifications import notification_manager
        notification_manager.notification_ready.disconnect(_log_notification)
    except Exception:
        pass
    watcher = _state["watcher"]
    app = QApplication.instance()
    if watcher is not None and app is not None:
        app.removeEventFilter(watcher)
    _state["watcher"] = None


class _MessageWatcher(QObject):
    """Writes into the log, whichever part of the program (the tool,
    napari, a plugin) is involved:
    - each message box as it appears (its title, text and buttons);
    - (0.26.0, the user's wish) each other dialog as it appears (its title
      and kind, e.g. napari's choice of a reader);
    - each drop of files: onto which widget, in which window, and what was
      dropped, also when napari takes it and the tool does nothing.
    Installed on the whole application, so it sees every event first: it
    only compares the event's type, which is quick, and lets every event
    through."""

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.Show and isinstance(obj, QDialog):
            if isinstance(obj, QMessageBox):
                buttons = ", ".join(button.text().replace("&", "")
                                    for button in obj.buttons())
                LOGGER.info("Message box %r: %s [buttons: %s]",
                            obj.windowTitle(), obj.text(), buttons)
            else:
                LOGGER.info("Dialog %r shown (%s)", obj.windowTitle(),
                            type(obj).__name__)
        elif kind == QEvent.Type.Drop:
            mime = event.mimeData()
            if mime is not None and mime.hasUrls():
                what = ", ".join(url.toLocalFile() or url.toString()
                                 for url in mime.urls())
            else:
                what = "no files (" + ", ".join(
                    mime.formats() if mime is not None else []) + ")"
            window = obj.window() if hasattr(obj, "window") else None
            LOGGER.info("Drop onto %s in the window %r: %s",
                        type(obj).__name__,
                        window.windowTitle() if window is not None else "",
                        what)
        return False
