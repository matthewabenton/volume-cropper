---
title: "Volume Cropper 0.26.1"
subtitle: "Patch notes: what is new since 0.8.1 (beta, 17 December 2026)"
lang: en
---

Everything here is explained in the user guide (`USER_GUIDE_<version>.pdf`). The
full technical list is in `CHANGELOG.md`.

# 0.26.1 (17 December 2026): a clearer memory line

## Small changes

- **The memory line is one line:** how much memory Volume Cropper uses,
  and how full its memory cache is, for example "Memory used: 2.0 GB
  (cache 40 % full)". The computer's free memory is no longer shown.
  *Settings* (tab *Window*) also shows how full the cache is, next to its
  size.
- **The memory line stands out:** it sits on a lighter strip, so that it
  is easier to see and clearly not part of the panel, which scrolls while
  the line stays. Same place and size as before.

## Bug fixes

- **The cache could look larger than the memory used,** for example
  "Memory used: 2.0 GB (cache 4.0 GB of 4.0 GB)". napari counts some data
  more than once (as read from the file, and again as a view uses it), so
  its GB figure was 2 to 3 times the memory the cache really takes. The
  line now shows how full the cache is instead.

# 0.26.0 (15 December 2026): timepoints in the Autocropper and the crop windows, dropped images, a log file

## New features

- **Timepoints in the crop windows:** for a time-lapse, both crop windows
  have a *Timepoints* box: *First* and *Last* (counted 1, 2, 3 like Fiji's
  frames, with their times), *Every* (keep every n-th timepoint) and *All
  timepoints*, for every region of the crop, as its channels are. A line
  below says what the crop keeps, e.g. "58 timepoints: 40 to 950 min,
  every 20 min."; the list of regions counts them in each region's size.
  It starts with the Autocropper's *First* and *Last*, every one. Crop
  regions no longer have timepoints of their own in the window (until now
  in the *Ranges* part, hidden at first since 0.24.0).
- **Timepoints searched by the Autocropper:** the same fields in the
  Autocropper (greyed out unless a time-lapse is open) set the timepoints
  that *Fit region to object*, *Fit all regions* and *Fit to seeds*
  search: with every 10th timepoint, about 10 times faster. The two are
  separate: for example, search every 10th timepoint, then crop every
  timepoint, with a region that moves with the object in between.
- **A log file for problem reports:** tick *Keep a log file* in
  *Settings* (tab *Window*), or start with `--log` for one session. It
  records the versions in use, what the tool did, its messages and
  dialogs, files dropped onto the window, napari's error messages with
  their details, and what the terminal window shows.
  See *Getting help* in the guide. `--version` prints the version.

## Small changes

- **No crosshairs on 2D images** (one z plane): they show only the XY
  view, so there is no other view's plane to mark. The *crosshairs* tick
  box is greyed out for them.

## Bug fixes

- **Images dropped onto the window** now open in Volume Cropper, as with
  *Open…* (with *What to load*). Until now napari opened a dropped image
  itself: it showed, but the panel did not know it, so *Levels* stayed
  greyed out and *New region* did nothing. An image napari opens by other
  means (its *File* menu) now leads to a question that offers to open it
  in Volume Cropper.
- **An error with the threshold outline on 2D images:** with the
  Autocropper's own threshold shown on a 2D image (for example a 2D
  time-lapse), every move of the crosshair printed an error ("Input array
  must be at least 2x2"). That no longer happens.

# 0.25.0 (11 December 2026): the memory line

- **The memory line** under the panel, like the memory figure in Fiji's
  status bar: how much memory Volume Cropper uses, how much of that is the
  memory cache, and how much the computer still has free. **Free memory**
  empties the cache and frees memory no longer in use, then says how much
  was freed. Data the views still show stay in memory: switch off the 3D
  view or channels you don't need first to free those too.
- **"Opened:" instead of "Loaded:"** in the *Image* part: "Loaded: the
  whole image" read as if all of the image were in memory. It now names
  the part of the image opened, and says that the views read only the
  parts they show.
- **The guide's title page** names its version again (0.24.1's still said
  0.24.0).

# 0.24.1 (9 December 2026): fixes

- **Calibration "entered" although you typed nothing:** for a file read
  into memory, *What to load* shows the voxel size and frame interval
  rounded to 6 decimals, and the rounding alone counted as a value you
  had entered (e.g. a CZI's frame interval). Values left as filled in are
  now the file's own, exact values.
- **Switching a channel back on was slow with *Focus* on XY** (more than
  10 seconds on a large 4-channel image on a network drive): the hidden
  XZ and YZ views still loaded their whole planes, far more data than the
  memory cache could keep. Views hidden by *Focus* now read nothing until
  *Show all* brings them back; switching channels in XY alone reads only
  what XY shows.
- **The Autocropper's console error** ("Length of values (2) does not
  match length of index (4)"): the regions' shapes in one view could be
  drawn twice at once. That can no longer happen.
- **Finish region** right after *New region*, with nothing drawn, now
  keeps the new region (the loaded image, or its middle half with the 3D
  view on) and says so in the status bar. Before, it removed the region
  without a word.
- **Clearer Image part** for files read into memory: "1 smaller copy";
  which calibration values you entered, in words; and the crops' file
  type ("OME-TIFF files (.ome.tif)").
- **Settings** starts with a few lines on what it is: your own default
  settings, where they are kept, and that some are advanced settings.

# 0.24.0 (4 December 2026): a tidier window, crop windows, editing in 2D

A new look, from a round of feedback on 0.23.5. The environment is
unchanged, and the plugin keeps working without installing it again. If
the launcher now says that the conda environment "volume_cropper" was
not found, create it once: its message shows the command (see also
*Installing it* in the user guide).

- **Cropping, new:** the *Output* part has two buttons, **Crop and save
  as OME-Zarr…** and **Crop and save as TIFF…**. Each opens a window
  where you choose the output folder, the channels and the crop regions
  (each with its size), see the total, and press *Crop*. *Crop selected*,
  *Crop all* and *Save as TIFF…* are gone. The channels chosen there apply
  to every region of that crop (per-region channels remain in regions
  files, for the notebook and the command line).
- **A TIFF of the whole image,** without drawing a region: the TIFF
  window lists *Whole image* (ticked when there are no regions).
- **Drag a region's edges in XY, XZ and YZ,** as in 3D: with *Move view*,
  the selected region has a dot on each edge and a diamond in its centre.
  Drag an edge, a corner or the centre; Shift resizes around the centre,
  Ctrl rounds the values.
- **The side views' own resolution:** the View part has *XY resolution*
  and *XZ/YZ resolution*. *Like XY* (new, at first) keeps XZ and YZ at the
  level XY shows: before, they could read many times more data than XY.
  Both lists show each level's voxel size in z, y and x.
- **The status bar** shows the position on all three axes and the value
  of each shown channel under the pointer, in XY, XZ and YZ; the drawing
  keys are listed on its right.
- **Settings** has tabs (*Window*, *View*, *Autocropper*, *Crop
  windows*). The memory cache, *Link zoom/pan* and napari's layer panels
  moved there from the View part. The *Ranges* part (number fields for
  start and stop) is hidden unless you tick *Show the Ranges part*.
- **Less text:** shorter tooltips (one or two sentences; the details are
  in the guide), no "Read … in … s" line, no "checked OK" lines after a
  crop (every crop is still checked; a failed check still warns), no
  help text under the regions, no summary under the Ranges (warnings
  still show), no text lines under the Levels histogram (point at it
  instead). *Open last crop in a new window* is gone: open crops with
  *Open…*. *Save regions…* sits next to *Load regions…*.
- **Projections** start only once you choose a depth: the list starts at
  *choose depth…*, so choosing *Max* no longer reads the whole depth at
  once.
- **Fixes:**
  - napari's keys for its other shape tools (E, L, T, 7 …) no longer make
    shapes on the crop regions.
  - *Select* and *Edit points* no longer show a hidden rectangle inside a
    region; a region's rectangle can no longer be turned.
  - Images with 3 or 4 z planes (30 pixels wide or more) open again:
    napari took them for colour (RGB) images. This was broken in 0.23.6
    too.
  - The launchers start the tool only in its own conda environment,
    `volume_cropper` (or the one named in `VOLUME_CROPPER_ENV`). Until
    0.23.6, without it, they used an environment called `napari-env`
    instead, where the window could stop with an error about a missing
    package such as matplotlib. Now they stop and say how to create the
    tool's environment.

# 0.23.6 (3 December 2026): fixes from a code review

- **Zeiss CZI:** choosing a single z plane in *What to load* stopped
  with an error ("axes don't match array"), and so did reading the end
  of a z-stack of 17, 33, 49 ... planes. Fixed, and checked on a real
  confocal z-stack with three channels.
- **While a crop is being written,** *Open…* and *What to load* are
  greyed out: opening another image could close the file the crop was
  still reading (for example a zipped OME-Zarr). The crop regions can
  still be changed; the crop uses them as they were when it started.
- **The crop buttons** (*Crop selected*, *Crop all*, *Save as TIFF…*)
  now say why nothing happens: no image open, no crop region yet, or
  none selected.
- **Wording:** "crop region" everywhere in the window. If a crop's
  check against the image ever fails, the message asks you to report
  it on the tool's GitHub page.
- **Safety:** an OME-TIFF whose information names linked files that
  lead outside its folder is refused (folders of TIFFs already were);
  the size check for zipped OME-Zarr images works for any size.
- **Python:** Volume Cropper now says it needs Python 3.12, 3.13 or
  3.14 (it said "3.11 or newer", which its packages do not allow). The
  environment still installs 3.14: no new environment is needed.
- **README and guide:** on a Mac or Linux computer where conda is not
  set up in the terminal, one extra command comes first; *Open…* is a
  menu. The notebook's texts no longer describe one group's set-up.

# 0.23.5 (30 November 2026): memory freed when a window closes

- **Memory:** a window that had cropped or saved a TIFF stayed in the
  computer's memory after it was closed, with its image, until Volume
  Cropper itself was closed. Now closing it frees the memory, as for
  any other window.
- **README:** a statement on how the tool was made: the code was
  written entirely by Claude; designed and tested by Matthew Benton.
- Nothing else changes in how you use the window: no new environment
  is needed. (For developers: the tests now run with pytest, see
  `DEVELOPERS.md`.)

# 0.23.4 (30 November 2026): a README and a guide for anyone

Nothing changes in the tool itself.

- **README:** written for everyone who finds Volume Cropper on GitHub,
  with a step-by-step installation for beginners and a five-minute
  quick start.
- **User guide (`USER_GUIDE_0234.pdf`):** installing starts from the
  download on GitHub, a shared copy on a network drive is described as
  an option for groups, and problems and wishes go to the tool's GitHub
  page (new chapter *Getting help*).

# 0.23.3 (30 November 2026): drawing on BARD without a graphics card

- **BARD:** on a remote desktop without a graphics card, the window
  crashed as soon as it drew anything ("no valid context"). It now
  draws there as everywhere else. Desktops with a graphics card were
  not affected. `volume_cropper.sh --napari` (napari itself, with the
  plugin) has the same fix.
- Nothing else changes: no new environment is needed, and the plugin
  keeps working without installing it again.

# 0.23.2 (27 November 2026): the last review fixes

Nothing changes in how you use the window: no new environment is
needed, and the plugin keeps working without installing it again.

- **Safer with files from elsewhere, continued:** a zipped OME-Zarr
  made to fill the computer's memory when opened is refused; so is an
  image whose data are not numbers, a folder of TIFFs with links to
  files outside it, and saving regions over a file of another program.
- **volume_cropper.bat:** dropping a folder whose name contains `&` onto
  it can no longer make Windows run part of the name as a command. Such
  a name arrives cut off at the `&`: open that folder with *Open…*.
- **The notes for beta testers** (BETA_TESTING.pdf) are gone.
- **NOT_YET_TESTED.pdf** lists what has been tested by people now (a
  Mac, BARD, Windows, zipped OME-Zarr, Fiji opening the TIFFs, the
  Autocropper and its splitting).
- The user guide is now `USER_GUIDE_0232.pdf` (one sentence more, on
  dropping folders).

# 0.23.1 (27 November 2026): a cover picture

Nothing changes in the tool. The README (and README.pdf) now starts
with a picture of what Volume Cropper does. The user guide is the same
as for 0.23.0, now as `USER_GUIDE_0231.pdf`.

# 0.23.0 (27 November 2026): safer with files from elsewhere

Nothing changes in how you use the window: no new environment is
needed, and the plugin keeps working without installing it again.

- **Safer with files from elsewhere.** A review before publishing found
  ways in which a crafted file could make Volume Cropper read other
  files, or make Windows connect to another computer and send it your
  login. Now:
  - Leica: a .lif or .lof that names other files is refused; an .xlef
    experiment opens only if every file it names lies in its folder
    (tried on a real experiment: it opens as before);
  - TIFF: a Micro-Manager NDTiff index beside a TIFF is ignored (the
    TIFF is read as it is), and a folder of TIFFs is read file by file;
  - names from files (channels, axes, regions ...) are always shown as
    text in the window;
  - an OME-Zarr whose axis names or units hold < > & or " is refused;
  - a region name that starts with = + - or @ is saved with a ' in
    front, so that Excel shows it as text; Volume Cropper reads it back
    unchanged.
- **The notebook:** a copy of it kept in your own folder no longer finds
  the tool by itself. Set `TOOL_DIR` in its first code cell to the tool
  folder; if you forget, it stops and says so. The notebook in the tool's
  `examples` folder finds the tool as before.
- **Folders:** the tool is public now, so the README, the user guide and
  the environment file no longer name the folders of the group's network
  drive; they say `<tool folder>`. A note next to the shared tool
  folder lists them.
- **Demo images without a shared copy:** the guide says how to make them
  with two scripts in the tool's `dev` folder.
- The user guide is now `USER_GUIDE_0230.pdf`.

# 0.22.1 (27 November 2026): an open-source licence

Nothing changes in how the tool works: no new environment is needed, and
the plugin keeps working without installing it again.

- **Open source:** Volume Cropper now has a licence, the BSD 3-Clause
  licence (the file `LICENSE`, copyright EMBL and Matthew Benton): anyone
  may use, change and share it, as long as the copyright notice stays with
  it. This lets it be shared on GitHub with people outside the group.
- **README:** a short section for people outside the group, and who
  maintains the tool.
- The user guide is the same as for 0.22.0, now as `USER_GUIDE_0221.pdf`.

# 0.22.0 (25 November 2026): zoom the histogram to min–max, README as PDF

No new environment is needed (the same as for 0.17.0), and the plugin keeps
working without installing it again.

- **Levels: zoom to min–max.** A new tick box next to *log* spreads min to
  max across the histogram, with room on either side (a quarter of the
  distance between them) to drag them further out. The bins are computed
  again over that range, so a narrow range shows its detail, for example
  when a few very bright voxels squeeze everything else to the left. The
  axis follows when you let go of a line or type a value; to go further
  than the room shown, drag a line to the edge, let go and drag again. The
  numbers below the histogram still count all the voxels. *Settings…* can
  start every new window with it ticked.
- **README.pdf and BETA_TESTING.pdf:** the tool folder's start page and the
  notes for testers now come as PDFs too, for reading without a Markdown
  viewer.

# 0.21.0 (24 November 2026): new OME-Zarr formats, a tidier tool folder

No new environment is needed (the same as for 0.17.0). If you added Volume
Cropper to napari's menus (the plugin), it keeps working without installing
it again; napari's list of plugins may still say 0.20.0, but the panel shows
the right version.

## New formats

- **OME-Zarr 0.6** images open and crop like 0.4 and 0.5 ones; their
  crops are 0.6 too.
- **Zipped OME-Zarr** (`.ozx`, `.zip`): the whole image in one file. It
  opens like a folder (*Open… › Zipped OME-Zarr*), read piece by piece
  without unzipping, and its crops are zipped too. A zip made with
  compression (e.g. Windows' *Send to › Compressed (zipped) folder*) opens
  as well, but more slowly; the tool says so.
- **Collections** (one OME-Zarr holding several images, e.g. made by
  bioformats2raw, or an OME-Zarr 0.6 *scene*): a small window asks which
  image to open. Crops are named `<collection>_<image>_<region>`.

The user guide explains them (*OME-Zarr 0.6, zipped OME-Zarr and
collections*). They have not been tried on real lightsheet data yet (see
`NOT_YET_TESTED.pdf`).

## A tidier tool folder

The tool folder now holds only what you need to start: `README.md` (start
here), the launchers, and the folders `docs` (these notes, the user guide
and the other notes), `examples` (the notebook), `env` (the environment
recipe) and the program itself (`volume_cropper`, `napari_volume_cropper`).
Material for developers is in `dev` and `tests`.

- **Nothing changes** when you start it with `volume_cropper.bat` or
  `volume_cropper.sh`, or use it from napari's menus.
- **The notebook moved** to `examples/volume_cropper.ipynb`. A copy you
  made before stops with an error in its first code cell: copy the
  notebook again and fill in your parameters.
- **Your own Python scripts:** write `from volume_cropper import core as vc`
  instead of `import volume_cropper as vc`, and
  `from volume_cropper import file_images` instead of `import file_images`.
- **The command line** is now
  `python <tool folder>/volume_cropper/core.py <image>.zarr boxes.csv <output folder>`
  (it was `<tool folder>/volume_cropper.py`): change cluster job scripts
  that use it.

# 0.20.0 (17 November 2026): a major step

The version jumps from 0.17.2 to 0.20.0 to mark a big release; there is no
0.18 or 0.19. No new environment is needed (the same as for 0.17.0). On a
Mac it needs macOS 11 (Big Sur) or newer, as 0.17 did; the guide now says
so.

## Opening an image

- **Settings: what opening starts with.** The 2D and 3D resolutions can be
  chosen by voxel size (so that images from other set-ups open with the
  same detail), all channels or only the first, and whether *What to
  load* asks at all (if not, the image opens at once; a very large 3D view
  still asks).
- With a 2D resolution chosen, the views open zoomed in so that they
  really show it.
- A **"Loading…" box** says what is being read while the window is busy.

## The panel

- **napari's left panels are hidden at first.** The panel has its own
  *Channels* part (show, colour, and choose the channel for *Levels*),
  auto-contrast, and the drawing tools as buttons. *View: napari's layer
  panels (left)* brings napari's back.
- **Levels (histogram)** for one channel, with numbers: the values and
  counts, the contrast limits as lines you can drag, gamma (a dashed
  midtone line, as in Photoshop's *Levels*), and boxes for exact min, max
  and gamma. It shows the XY view as shown, the whole image, or what the
  selected crop region keeps. Contrast and gamma change only the display.
- **Settings: what new windows start with** for the Autocropper and the
  *View* part. The settings file now keeps only what you changed, so that
  later versions' new defaults reach you.

## Crop regions

- **Undo and redo** for every change to the crop regions (*Ctrl+Z*,
  *Ctrl+Shift+Z*, or the buttons under the list).
- **Several regions or polygons** can be selected and deleted at once.
- **Change a region in the 3D view:** drag the dot on a face to move that
  face, or the centre dot to move the region; *Shift* resizes around the
  centre, *Ctrl* snaps to round values, *Up* / *Down* nudge the last face
  by a voxel. A click on a region's frame in 3D selects it.
- **Preview crop with a projection** shows the projection of exactly what
  the crop keeps.
- **Outlines in 3D:** what the crop keeps, shown as see-through surfaces
  (all regions or only the selected one).
- **Fewer × marks** where they would crowd (zoom in to see them all), and
  *View: Show × marks* to hide them.

## Autocropper (experimental)

- **Your own threshold:** a slider, a number box and *Auto*, with a dotted
  orange outline of what lies above it in the 2D views, and a line in the
  *Levels* histogram.
- **What a seed finds:** the most stable part (as before), the brightest
  stable part, or the whole object.
- **Touching objects split between their seeds**, as in ilastik: put a
  seed on each object; where no threshold separates them, *Paint gap*
  lines mark the boundary, and *Recompute split* applies new lines.
  Overlapping objects are split too.
- **Outlines per slice (XY)** as an option; the parts of a split always
  get them.
- Seeds are shown in 3D, and one progress window covers a whole fit.

## Fixed

- Opening a second image at a chosen coarse resolution could fail
  ("IndexError: list index out of range").
- *Save as TIFF…* could leave an empty folder `.volume_cropper_tmp_…`
  next to the TIFF. It now tries again, says so if one stays, and clears
  old empty ones at the next save into that folder.
- Dragging in the 3D view is several times smoother.

# 0.17.2 (11 November 2026)

No new environment is needed (the same as for 0.17.0).

- **Leica tile scans open stitched.** A LIF tile scan (a mosaic) is
  listed twice in *What to load*: "… (stitched)", one image with each tile
  placed where its overlaps with its neighbours match best (a few seconds
  when you choose it), and "… (tiles)", the tiles one after the other as
  before. Tiles move by whole voxels only and nothing is blended: where
  tiles overlap, each voxel comes from the tile whose centre is nearest,
  so all values are the measured ones. The dialog says how well the
  overlaps matched; look at the seams before cutting across them. See
  *Tile scans (Leica LIF)* in the guide.
- **LAS X's merged images get a note:** LAS X blends tiles where they
  overlap, so their voxel values are not all the measured ones.
- **Colour (RGB) images** in LIF, CZI, ND2 and OIR files open as three
  channels, red, green and blue (they opened with the colours as z).
- **Lassos:** where a lasso goes over the same area twice (overshooting
  its start), that area is now kept in the shape; it was left out as a
  hole. **Crops with such polygons can differ from 0.17.1.** A polygon with
  (almost) no area, e.g. three clicks on a line, is refused.
- **The Autocropper** keeps following an object past timepoints where it
  does not find it (the crop region used to end there).
- **The user guide is now named after the version** (this one:
  `USER_GUIDE_0172.pdf`), so that it can be updated while someone has the
  old one open.

# 0.17.1 (10 November 2026): fixes

No new environment is needed (the same as for 0.17.0).

- **Polygons follow your drawing more closely.** Polygons drawn in one
  view (e.g. on a few XY slices) are now blended from one drawn slice to
  the next: the same outline on two slices gives a straight shape (it
  bulged before), and a quick extra slice drawn a little off no longer
  bends the shape far away. A lasso that overshoots its start, crosses
  itself or wobbles is filled as Fiji fills it (it could lose half of
  itself before). **Crops with polygons can differ from those made with
  0.17.0** (closer to what was drawn).
- **Safer with files from elsewhere.** An image or regions file that
  names files outside its own folder, or a network share, is refused; a
  multi-file OME-TIFF with a missing file is refused (its planes were
  zeros). *Overwrite earlier crops* replaces only an earlier crop of the
  same region of the same image (two images with the same name in
  different folders used to replace each other's crops and TIFFs).
- **Fixed in the window:** *What to load…* with a region selected
  crashed (always in the plugin); *Use this window…* crashed when napari
  showed 3D; a moving region dragged at the image's edge shrank at every
  timepoint; with channel 0 hidden the level shown was wrong; the
  Autocropper over one timepoint made no outline.
- **Fixed for files:** Olympus OIR channel names were one channel off; a
  LIF's time between frames could be 1000 times too long; the command line
  now writes a moving region's positions file.

# Since 0.8.1 (0.17.0)

# Before you start: update your environment once

Version 0.17.0 reads microscope files with a few new packages. In Miniforge
Prompt (Windows) or Terminal (Mac, Linux), run once:

```
conda env update -n volume_cropper -f "<tool folder>/env/environment.yml"
```

Without them everything else works; opening a LIF, CZI, ND2 or OIR file
then tells you this command.

# New

**Other files: TIFF and microscope files.** *Open…* now also opens TIFF and
OME-TIFF files (also OME-TIFF sets spread over several files), folders of
TIFFs (one file per plane, like Fiji's *Image Sequence*), and Leica LIF,
Zeiss CZI, Nikon ND2 and Olympus OIR files, without Bio-Formats. They are
read into memory: a *What to load* dialog chooses the image in the file,
the channels, the part to read and the calibration (as in Fiji's *Image ›
Properties*), and says whether it fits into memory. Their crops are TIFFs
(Fiji TIFF or OME-TIFF), checked voxel by voxel. 2D images (e.g. a 2D
movie) show only the XY view.

**Save as TIFF… for Fiji.** Saves the selected region straight to a TIFF at
the resolution you choose (full resolution or a coarser level), calibrated
for Fiji (voxel size, frame interval, position, channel names and colours).
**Compress TIFFs (zstd)** makes them about half the size (Fiji then opens
them through Bio-Formats).

**Cropping in time.** The *t* fields count timepoints 1, 2, 3 … like Fiji.
**Every n-th timepoint** keeps only every n-th timepoint of a region's
range (the crop's frame interval is then n times longer). A region's lines
fade at timepoints its crop does not keep.

**Crop preview.** *View → Preview crop: in the main views* shows in black
everything the selected region's crop will not contain on the slice shown.
*Zoom to region* fits the 2D views to the selected region.

**Autocropper (experimental).** Fits crop regions to bright objects by
itself, for example a single embryo, in 3D and over time:

- *Fit region to object* (inside a region, or in the whole loaded image),
  *Fit all regions* (one object per rough region), and **seeds**: click
  on objects, then *Fit to seeds* gives one region per object, each with a
  threshold of its own, followed through time from the seed. Seeds turn the
  colour of the region they gave, follow it through time, and are listed
  in a table (click a row to go there).
- *Dim parts too* keeps an object's dim parts; *Outline (silhouettes)* also
  shapes the region to the object's outline in XY, XZ and YZ.
- **Regions that move with the object** (time-lapses): one region of one
  size that follows a drifting embryo, cropped into one time-lapse in which
  the embryo stays in place. A file `<crop>_positions.csv` says where each
  timepoint came from. With *Outline*, every timepoint gets its own outline
  of the object (slower on large data; the panel warns).
- *Undo fit* takes the last fit back.

It has been tried on synthetic images only: please check its regions on
your data, and report how it does on GitHub Issues.

**In napari's own window (optional plugin).** Install once with
`volume_cropper.bat --install-plugin` (or `install_napari_plugin.bat`);
napari then has *Plugins › Volume Cropper*, which crops image layers you
opened in napari (with any reader) or opens Volume Cropper windows.

# Changed

- **The panel** has parts that open and close with a click on their title,
  and remembers them. **Settings…** keeps your own choices between sessions
  (only for you, never in the shared folder).
- **Output** is simpler: *Smallest level*, *Parallel workers* and *Keep
  position* are gone from the window (crops keep levels down to 64 voxels,
  write with 8 threads and keep their position; the notebook and the
  command line still have them). *Channels to crop* and *Save regions…*
  are under *Output*.
- napari's layer list shows only your image channels and *crop regions*.
- The × marks (where another view's polygons cross the slice) are drawn in
  that view's colour: blue XY, green XZ, red YZ.
- Scrolling the panel with the mouse wheel no longer changes the number
  fields it passes over.
- The regions file can hold `t_step` (every n-th timepoint) and, for
  moving regions, `track`, with their outlines per timepoint in a file next
  to it (`<file>_outlines_per_timepoint.json`); older files read as before.

# Fixed

- Saving a compressed TIFF: the progress bar stopped at 99 % (the TIFF was
  complete; the last step was not shown).
- Opening another image could end in an error in napari's layer list
  ("'NoneType' object has no attribute 'height'").
- The crop check reported "fill_value differs from the source" for float
  images whose fill value is NaN.
- Many smaller fixes from three reviews of the new parts (see
  `CHANGELOG.md`).

# Not changed

OME-Zarr crops are cut, written and checked as in 0.8.1, and old regions
files and crops work as before. What could not be tested yet is listed in
`NOT_YET_TESTED.pdf`.
