"""The notes for a GitHub Release page of the public repo (0.26.0, the
user's wish of 2026-12-15: Release pages with notes, like EuBI-Bridge's).

Usage:  python dev/release_notes.py VERSION [VERSION ...] --out FOLDER
                                    [--source REF]

For each version, writes into FOLDER:
- vVERSION.md:        the notes (the body of the Release page);
- vVERSION.title.txt: its title, e.g. "Volume Cropper 0.25.0 (beta): the
  memory line".

The text is the version's section of docs/PATCH_NOTES.md, which is
written for users and is public already. It is read from git, at the
version's tag (or at --source, e.g. the newest public tag, so that every
section comes from one public copy), never from the working folder. The
script only writes files: publishing them (gh release create) is a
separate step, done with the user's OK.

The Release pages have up to three sections, "### New features", "###
Small changes" and "### Bug fixes" (the user's wish, 2026-12-15; empty
ones are left out). A PATCH_NOTES section written with those headings
("## New features" ...) comes out that way; an older one (plain bullets)
must be sorted by hand before publishing, as 0.23.0 to 0.25.0 were. The
published notes are kept in dev/release_notes/ (vX.Y.Z.md and
vX.Y.Z.title.txt): GitHub keeps a Release's text outside git, so the
backups would not have it otherwise.

Publishing, with the user's OK (gh, GitHub's own command-line tool, in
env claude-utils; logged in once by the user with "gh auth login"):
    gh release create vX.Y.Z --repo matthewabenton/volume-cropper
        --verify-tag --latest --title "<title>" --notes-file vX.Y.Z.md
(--verify-tag: only for a tag that is there already, never a new one.)

Changes to the text:
- a first line with the release date (GitHub shows the day the Release
  page was made, which for older versions is later than the release);
- lines wrapped at 72 characters in the file are joined again: GitHub
  may show each line break of a Release's notes as a break on the page;
- sub-headings ("## ...") become "### ...";
- a last line links the user guide PDF and the CHANGELOG of that version.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_URL = "https://github.com/matthewabenton/volume-cropper"
TOOL = Path(__file__).resolve().parents[1]

# A section heading in PATCH_NOTES.md, e.g.
# "# 0.25.0 (11 December 2026): the memory line"; the subtitle after the
# colon is optional.
HEADING = re.compile(r"^# (\d+\.\d+\.\d+) \(([^)]*)\)(?::\s*(.*))?$")
# The start of a list item ("- ", "* " or "1. "), with its indentation.
ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s")


def git(*args: str) -> str:
    """Run git in the tool folder and return what it prints."""
    return subprocess.run(["git", "-C", str(TOOL), *args], check=True,
                          capture_output=True, text=True,
                          encoding="utf-8").stdout


def section(notes: str, version: str) -> tuple[str, str, list[str]]:
    """(date, subtitle, lines) of the version's section of PATCH_NOTES.md.
    The section runs from its heading to the next "# " heading."""
    lines = notes.splitlines()
    for start, line in enumerate(lines):
        match = HEADING.match(line)
        if match and match.group(1) == version:
            break
    else:
        raise SystemExit(f"No section for {version} in PATCH_NOTES.md")
    end = start + 1
    while end < len(lines) and not lines[end].startswith("# "):
        end += 1
    return match.group(2), match.group(3) or "", lines[start + 1:end]


def unwrap(lines: list[str]) -> list[str]:
    """Join wrapped lines: a line that starts nothing new (no heading, no
    list item, not after a blank line) continues the line before it."""
    out: list[str] = []
    for line in lines:
        if not line.strip():
            out.append("")
        elif (line.startswith("#") or ITEM.match(line) or not out
              or not out[-1].strip()):
            out.append(line.rstrip())
        else:
            out[-1] = out[-1] + " " + line.strip()
    while out and not out[0].strip():          # no blank lines at the ends
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return out


def notes_for(version: str, source: str | None) -> tuple[str, str]:
    """(title, body) of the Release page for one version."""
    tag = f"v{version}"
    notes = git("show", f"{source or tag}:docs/PATCH_NOTES.md")
    date, subtitle, lines = section(notes, version)
    title = f"Volume Cropper {version} (beta)"
    if subtitle:
        title += f": {subtitle}"
    body = [f"Released on {date}.", ""]
    for line in unwrap(lines):
        body.append("#" + line if line.startswith("## ") else line)
    # the user guide of that version, by its file name at the tag (or at
    # --source, for a preview before the tag exists)
    guides = [name for name in git("ls-tree", "--name-only",
                                   source or tag, "docs/").split()
              if re.fullmatch(r"docs/USER_GUIDE_\d+\.pdf", name)]
    links = []
    if guides:
        name = guides[0].split("/")[-1]
        links.append(f"the user guide, [{name}]({REPO_URL}/blob/{tag}/"
                     f"docs/{name}) (also in the download, folder docs)")
    links.append(f"the full technical list, [CHANGELOG.md]({REPO_URL}/"
                 f"blob/{tag}/docs/CHANGELOG.md)")
    body += ["", "---", "", "More: " + "; ".join(links) + "."]
    return title, "\n".join(body) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("versions", nargs="+", help="e.g. 0.25.0")
    parser.add_argument("--out", required=True, type=Path,
                        help="folder for the notes files")
    parser.add_argument("--source", help="git ref to read PATCH_NOTES.md "
                        "from (default: each version's own tag)")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    for version in args.versions:
        title, body = notes_for(version.lstrip("v"), args.source)
        stem = f"v{version.lstrip('v')}"
        (args.out / f"{stem}.md").write_text(body, encoding="utf-8")
        (args.out / f"{stem}.title.txt").write_text(title + "\n",
                                                    encoding="utf-8")
        print(f"{stem}: {title} ({len(body)} characters)")


if __name__ == "__main__":
    sys.exit(main())
