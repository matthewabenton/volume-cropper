# Volume Cropper

[![License: BSD-3-Clause](https://img.shields.io/badge/license-BSD--3--Clause-blue.svg)](https://github.com/matthewabenton/volume-cropper/blob/main/LICENSE)
[![Python 3.12 to 3.14](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14-blue.svg)](https://github.com/matthewabenton/volume-cropper/blob/main/env/environment.yml)
[![napari 0.9.2](https://img.shields.io/badge/napari-0.9.2-blue.svg)](https://napari.org)
[![Platforms: Windows, macOS, Linux](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#system-requirements)
[![Status: beta](https://img.shields.io/badge/status-beta-orange.svg)](https://github.com/matthewabenton/volume-cropper/blob/main/docs/NOT_YET_TESTED.pdf)

![Volume Cropper: draw regions at low resolution, save them at full resolution. The XY, YZ and XZ views of a synthetic demo image (embryo-like objects in tissue), with crop regions as solid lines and the polygon outlines of the selected one dashed, and that crop turned in 3D.](docs/images/cover.png)

**Draw regions at low resolution. Save them at full resolution.**

Volume Cropper is a desktop application, built on [napari](https://napari.org),
for cutting regions out of large 3D and 4D microscopy images. It shows the image at a
resolution of your choice, lets you draw crop regions in four
linked views, and saves each region at full resolution as a new
[OME-Zarr](https://ngff.openmicroscopy.org) image in the same format as the
source. Only the parts you look at are read, so even images of a terabyte
open quickly, also from a network drive.

It is made for researchers without programming experience: everything is
done in the window. A Jupyter notebook and a command line are there for
very large or repeated crops.

**Status:** beta, version 0.24.1. What is new:
[PATCH_NOTES.pdf](docs/PATCH_NOTES.pdf). What has and has not been tested
yet: [NOT_YET_TESTED.pdf](docs/NOT_YET_TESTED.pdf).

**Disclaimer:** All of the code in this repository was written by Claude,
Anthropic's AI model. As a biologist and microscopist, I needed a tool
like this and could not find one, and I do not have the programming
skills to write it myself. I designed it, tested it extensively (on
synthetic and real lightsheet data, on Windows, macOS and Linux,
alongside about 300 automated tests) and took care that it relies only on
established, widely used open-source packages. I do not, however,
understand the code base myself. Feedback is very welcome: please open an
[issue](https://github.com/matthewabenton/volume-cropper/issues) (the
guide's *Getting help* says how to add a log file).

## Features

- **Opens large images without loading them.** OME-Zarr 0.4, 0.5 and 0.6,
  also zipped into one file (`.ozx`, `.zip`) and collections of several
  images. You first choose what to load (channels, a part of the image, a
  resolution level), and only what is on screen is read.
- **Crops in the source's own format.** Each crop is a complete OME-Zarr of
  the same version, data type, chunks, shards, compression and resolution
  levels (cut out level by level, not recomputed), with the OME metadata
  and a record of where it came from. Every crop is checked against the
  source after writing. The source image is only read, never changed.
- **Four linked views.** XY, YZ, XZ and 3D, with crop regions drawn as
  boxes that freehand outlines can shape, resized by dragging their edges
  in any view, and a preview of exactly what will be saved.
- **A TIFF for Fiji.** Any region, or the whole image, can also be saved as
  a TIFF at a resolution of your choice that Fiji opens directly.
- **TIFF and proprietary microscope formats too.** TIFF, OME-TIFF, Leica
  LIF (tile scans stitched), Zeiss CZI, Nikon ND2 and Olympus OIR files
  are read into memory, and their crops are saved as TIFF.
- **Time-lapses.** Crop a range of timepoints or every n-th one, with
  regions that can move over time.
- **Autocropper (experimental).** Fits a region to a bright object, such as
  an embryo, by itself, also over time.
- **Large crops without the window.** Regions saved from the window can be
  cropped by a notebook or the command line, for example on a JupyterHub
  or a cluster node close to the data.
- **napari plugin (optional).** Crop image layers that napari opened with
  another plugin.

![The Volume Cropper window with the synthetic demo image: the XY, YZ, XZ and 3D views with a crop region and its outline, and the panel with the image, view, channel and Levels settings on the right, and the crop buttons below.](docs/images/main_window.jpg)

## System requirements

- **Operating system:** Windows 10 or 11, macOS 11 (Big Sur) or newer
  (Apple Silicon or Intel), or Linux, including remote Linux desktops.
- **Disk space:** about 3 GB for the conda environment, installed once.
- **Memory:** OME-Zarr images are read in parts, so an ordinary desktop
  computer can crop images much larger than its memory. TIFF and microscope
  files are read into memory (the part you choose to load), so they need
  memory to match; the tool estimates it before loading.
- **Graphics:** a graphics card helps the 3D view but is not required.
- **conda:** [Miniforge](https://github.com/conda-forge/miniforge)
  (recommended), Miniconda or Anaconda.
- **Python:** 3.12, 3.13 or 3.14 (the environment installs 3.14). Not yet
  3.15: some of the packages Volume Cropper needs have no 3.15 version yet.

## Installation

Volume Cropper is not yet on PyPI or the napari hub. You download it, then
create one conda environment: a self-contained set of Python packages in
tested versions, listed in the file
[environment.yml](env/environment.yml).
Nothing else on your computer changes. Installing takes 5 to 15 minutes,
once.

If you have never used conda or a terminal before, follow the four steps
below exactly. The user guide,
[USER_GUIDE_0260.pdf](docs/USER_GUIDE_0260.pdf), has the same steps with
more detail.

### Step 1: install conda (once)

Skip this step if you already have conda (Miniforge, Miniconda or
Anaconda).

- **Windows:** download the
  [Miniforge installer for Windows](https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Windows-x86_64.exe),
  run it, and choose to install it "Just Me". Afterwards you use conda
  from **Miniforge Prompt** in the Start menu.
- **Mac and Linux:** open a terminal (on a Mac: *Applications › Utilities ›
  Terminal*) and type these two commands, the first to download the
  installer and the second to run it:

  ```sh
  curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
  bash Miniforge3-$(uname)-$(uname -m).sh
  ```

  Accept the licence and the suggested folder. When it asks whether to
  initialize conda, the default answer (no) is fine: Volume Cropper finds
  conda by itself.

### Step 2: download Volume Cropper

Click the green **Code** button at the top of this page, then **Download
ZIP**, and unzip the file into a folder of your own, for example your
Documents folder. The unzipped folder is the **tool folder**; below,
`<tool folder>` stands for its path. With git,
`git clone https://github.com/matthewabenton/volume-cropper.git`
does the same. A ZIP
of each released version is on the
[tags page](https://github.com/matthewabenton/volume-cropper/tags).

### Step 3: create the environment (once)

- **Windows:** open **Miniforge Prompt** from the Start menu. Type
  `conda env create -f ` (with a space at the end), drag the file
  `environment.yml` from the tool folder's `env` folder into the window
  (this types its path), and press Enter.
- **Mac and Linux:** in a terminal, type

  ```sh
  source ~/miniforge3/etc/profile.d/conda.sh
  conda env create -f <tool folder>/env/environment.yml
  ```

  The first line makes conda available in this terminal (use the folder of
  your conda if it is elsewhere; skip the line if `conda --version`
  already works). Tip: type `conda env create -f ` and drag
  `environment.yml` into the window.

Wait until it says `done`. You now have the environment `volume_cropper`.

### Step 4: start Volume Cropper

- **Windows:** double-click `volume_cropper.bat` in the tool folder. A
  black terminal window opens first (leave it open: it shows messages),
  then the Volume Cropper window. For a desktop shortcut, right-click
  `volume_cropper.bat` › *Show more options* › *Send to* › *Desktop
  (create shortcut)*.
- **Mac and Linux:** in a terminal, type `bash ` (with a space), drag
  `volume_cropper.sh` from the tool folder into the window, and press
  Enter. Keep the terminal open while you work. On a Mac, double-clicking
  `volume_cropper.sh` does not start it.

The window's title shows the version. To open an image straight away, add
its path after the command (`bash <tool folder>/volume_cropper.sh
<image>.zarr`), or on Windows drop the `.zarr` folder onto
`volume_cropper.bat`. Once the window is open, you can also drop an image
onto it. You never need to activate the environment to start the tool:
the launchers do it.

**Remote Linux desktops:** the launcher chooses how napari draws (with the
desktop's graphics card through VirtualGL, or on the processor through
EGL) and prints its choice in the terminal. That line is normal.

### Updating and removing

- **Updating:** download the new version (step 2) and use it instead of
  the old folder. The environment stays as it is; if a version needs a
  changed environment, its patch notes say so and give the command
  (`conda env update -n volume_cropper -f <tool folder>/env/environment.yml`).
- **Removing:** `conda env remove -n volume_cropper`, then delete the tool
  folder.

### A shared copy for a group (optional)

A group can keep one tool folder on a network drive and start it from
there, so that everyone always has the current version. Each person then
does steps 1 and 3 only, with the shared copy's `env/environment.yml`, and
starts the shared copy's launcher. Please don't change the files of a
shared copy.

### If the installation does not work

- **"conda is not recognized" or "command not found":** on Windows, use
  Miniforge Prompt, not the Command Prompt or PowerShell. On Mac and Linux,
  type `source ~/miniforge3/etc/profile.d/conda.sh` first (with the folder
  of your conda).
- **"The conda environment "volume_cropper" was not found":** create it
  (step 3). The launchers use no other environment in its place.
- **The environment already exists** (from an earlier version), or the
  window stops with "No module named …": update it with
  `conda env update -n volume_cropper -f <tool folder>/env/environment.yml`.
- **conda is in an unusual folder, or the environment has another name:**
  set `VOLUME_CROPPER_CONDA` or `VOLUME_CROPPER_ENV` before starting the
  launcher.
- More in the user guide, chapter *If something goes wrong*.

## Quick start: a first crop in five minutes

1. **Make the demo image** (once, a few minutes): in Miniforge Prompt
   (Windows) or a terminal (Mac and Linux), type

   ```sh
   conda activate volume_cropper
   python <tool folder>/dev/make_demo_embryos.py <demo folder>
   ```

   where `<demo folder>` is a new folder of your own. This writes
   `embryo_tissue_demo.zarr`: six synthetic embryo-like objects in tissue,
   with three channels. On a Mac or Linux, if `conda activate` gives an
   error (conda was installed without `conda init`), first type
   `source ~/miniforge3/etc/profile.d/conda.sh` (with the folder of your
   conda, if it is elsewhere).
2. **Open it:** start Volume Cropper, press **Open…** (top right), choose
   *OME-Zarr image (.zarr folder)…* and pick the folder
   `embryo_tissue_demo.zarr`. In the *What to load* dialog, press **Load**.
3. **Draw a crop region:** press **New region** (under *Crop regions*),
   hover over the XY view (top left), press **R** and drag a rectangle
   around one of the objects. The region `crop01` appears in all views.
4. **Set its depth:** press **Move view** (or the key **Z**), then in the
   XZ view (bottom left) drag the region's top and bottom edges. Press
   **Finish region**.
5. **Crop:** under *Output*, press **Crop and save as OME-Zarr…**. In its
   window, choose an output folder of your own with *Browse…* (never inside
   the image) and press **Crop**. When the *Output* part says "Done.", open
   the crop with *Open…* to look at it.

The user guide continues from here: outlines, previews, time-lapses, the
Autocropper and microscope files.

## Large crops: notebook and command line

For very large crops, or to work on a cluster node or a JupyterHub close
to the data, save the regions from the window (*Save regions…*, a CSV
file) and crop them without a window:

- with the notebook [volume_cropper.ipynb](examples/volume_cropper.ipynb),
  which shows previews and checks (the copy in `examples/` finds the tool
  by itself; a copy elsewhere needs `TOOL_DIR` set in its first code cell);
- or with the command line, from any folder, in the `volume_cropper`
  environment:

  ```sh
  python <tool folder>/volume_cropper/core.py <image>.zarr regions.csv <output folder> --dry-run
  ```

  `--dry-run` only checks the regions and plans the crops; run the same
  command without it to crop. `--help` lists all options.

## Inside napari (optional plugin)

Volume Cropper can also be started from napari's own menus, for example to
crop image layers that napari opened with another plugin's reader.

1. Install the plugin once: double-click `install_napari_plugin.bat`
   (Windows), or type `bash <tool folder>/volume_cropper.sh
   --install-plugin` (Mac and Linux).
2. Start napari in the `volume_cropper` environment
   (`conda activate volume_cropper`, then `napari`; on remote Linux
   desktops `bash <tool folder>/volume_cropper.sh --napari`).
3. Use *Plugins › Volume Cropper* or *Layers › Data › Crop selected
   layers…*. Volume Cropper opens in a window of its own. *File › Open
   Sample › Volume Cropper* opens a small synthetic image to try it.

`--uninstall-plugin` removes the plugin again.

## Documentation

- [USER_GUIDE_0260.pdf](docs/USER_GUIDE_0260.pdf): the user guide, from
  installing to every part of the window, time-lapses, the Autocropper,
  large crops and what to do when something goes wrong.
- [PATCH_NOTES.pdf](docs/PATCH_NOTES.pdf): what is new in each version,
  for users. [CHANGELOG.md](docs/CHANGELOG.md): every change, in detail.
- [NOT_YET_TESTED.pdf](docs/NOT_YET_TESTED.pdf): what has and has not
  been tested yet.
- [DEVELOPERS.md](dev/DEVELOPERS.md): for developers: how the code is
  organised and tested, and the napari details it relies on.
- `README.pdf`: this page, to read without a Markdown viewer.

## Repository layout

| Path | What it is |
|---|---|
| `volume_cropper.bat`, `volume_cropper.sh` | launchers: Windows; Mac and Linux (also `--install-plugin`, `--uninstall-plugin`, `--napari`) |
| `install_napari_plugin.bat` | double-click to add Volume Cropper to napari's menus |
| `env/environment.yml` | the conda environment, with tested versions |
| `volume_cropper/` | the program: `core.py` crops without a window (also the command line); the window and its parts |
| `napari_volume_cropper/`, `pyproject.toml` | the napari plugin |
| `examples/` | the notebook for large crops |
| `docs/` | the user guide (PDF and source), patch notes, change log, what is not yet tested |
| `tests/` | the tests, run with pytest: `python -m pytest`, in an environment with the test tools of `env/environment-dev.yml` (about 300 tests, 25 to 35 minutes) |
| `dev/` | for developers: `DEVELOPERS.md`, the demo image scripts and check scripts |

## Getting help and reporting problems

Please open an [issue](https://github.com/matthewabenton/volume-cropper/issues)
for problems, questions and wishes. Say what you did, what you expected
and what happened, which version you use (the window's title shows it) and
on which operating system. A screenshot of the window and of its terminal
window helps most.

## Citing

If Volume Cropper helps your research, please cite it with the version you
used (each crop records the version that made it, in its provenance):

> Benton, M. (2026). Volume Cropper (version 0.24.1) [Computer software].
> EMBL. <https://github.com/matthewabenton/volume-cropper>

## Authors and acknowledgements

Designed and tested by Matthew Benton (EMBL). The code and its
documentation were written by Claude Opus 5.5 (Anthropic), in Claude Code
for Visual Studio Code.

Volume Cropper builds on many open-source packages, among them
[napari](https://napari.org), vispy and Qt for the window;
[zarr](https://zarr.dev), ome-zarr-py and dask for OME-Zarr; numpy, scipy
and scikit-image; tifffile, liffile, czifile, oirfile, nd2 and imagecodecs
for microscope files; and matplotlib. The full list, with versions, is in
[environment.yml](env/environment.yml).

## License

Volume Cropper is open source under the BSD 3-Clause licence: see
[LICENSE](LICENSE). Copyright (c) 2026 EMBL (European Molecular Biology
Laboratory), Matthew Benton. The packages installed into the environment
come with their own licences.
