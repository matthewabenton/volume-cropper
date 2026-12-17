---
title: "Volume Cropper 0.26.1"
subtitle: "What has not been tested yet (17 December 2026)"
lang: en
---

Volume Cropper is checked by about 300 automatic tests and by scripted runs
of the real window, on **synthetic images** made for the purpose (with
known true answers). Some parts have also been used on real data (see the
end). Everything below has **not** been tried yet, or only partly. If you
use one of these, please check the result and report how it went (an
issue on the tool's GitHub page), also when it worked.

# Computers

(A Mac, BARD and Windows have been tested: see the end.)

- **The cluster and the JupyterHub:** with 0.20.0 the command line ran
  on the cluster and the notebook on the JupyterHub (22 November 2026);
  0.21.0's command (`volume_cropper/core.py`) and the moved notebook
  have been run on Windows only.
- **Several people** using one shared copy at the same time.
- **`volume_cropper.sh --napari`** (napari itself with the plugin):
  since 0.23.3 it starts napari through `start_napari.py`, with the
  fix for desktops without a graphics card; run on Windows only (the
  file starts napari), not yet on Linux, BARD or a Mac.
- **The memory line (0.25.0):** measured on Windows only. On Linux
  (e.g. remote desktops) and a Mac, *Memory used* is the program's
  resident memory, as `top` shows it; not yet compared there.
- **Python 3.12 and 3.13** (the environment installs 3.14): all 341
  automatic tests of 0.26.1 passed under both (17 December 2026), with
  the same package versions, on Windows only. The window was tried
  briefly under both with 0.23.6, not yet with 0.24.0 or later.

# File formats

- **OME-Zarr 0.6, zipped OME-Zarr (.ozx, .zip), collections** (0.21.0):
  zipped OME-Zarr as `.zip` has been tested by people (see the end); the
  rest was tested on synthetic images, on images written by
  another program (ngff_zarr 0.43) and on two public `.ozx` examples, but
  not yet on real lightsheet data, not on large crops (several GB; the
  ZIP64 format for files over 4 GB was only checked on small files), and
  not for reading speed over a network drive (only on a local disk,
  where the zip read faster than the folder). Real 0.6 images may still
  be labelled `0.6.dev4` by their writer; such crops keep that label,
  which the official 0.6 checker does not accept (nor the source).
- **Nikon ND2:** no real file to hand; tested only through the reading
  library's own behaviour. Please compare your first ND2 with Fiji
  (Bio-Formats): voxel size, frame interval, channels, positions.
- **Olympus OIR (0.17.1):** tried on a few real files (z-stacks and a
  2D image): the parts read were identical to the
  reading library's own, and a crop of one (two channels) was read back
  identical. The channel names were one channel off before 0.17.1. Not
  compared with Fiji yet: please compare your first OIR's voxel size and
  channel names with Fiji. Not tried: time-lapses. The reader cannot read
  compressed or tiled (mosaic) OIR files.
- **Zeiss CZI:** tried on two files: a 2D movie (one scene, one
  channel; in 0.17.1 also cropped in time, every 4th timepoint and as a
  moving region) and, since 0.23.6, a confocal z-stack with three
  channels (the whole stack, ranges of planes and single planes read
  identical to the reading library's own; not yet cropped). Not tried:
  several scenes, tiles or mosaics, light-sheet CZIs with several views
  or illuminations, CZIs split over several files.
- **Leica LIF:** tried on seven files (z-stacks with one to five channels,
  2D images, tile scans and an RGB image). Since 0.17.2 an RGB image opens
  as three channels (red, green, blue, in the order liffile gives); please
  compare the colours of your first RGB LIF with Fiji. Not tried:
  time-lapses. LOF and XLEF (0.23.0): one real XLEF experiment was opened
  and read (images whose frames are .lof files and OME-TIFFs); a .lof
  opened on its own was not tried.
- **Stitched LIF tile scans (0.17.2):** tried on several real tile scans
  from one Leica confocal (2D and z-stacks). With tiles of 512 or 1024
  pixels, the tiles sat within a few pixels of LAS X's own placement, and the raw tiles' overlaps matched at least as well at
  Volume Cropper's places as at LAS X's. Overview scans with tiles of 64-128
  pixels differed from LAS X by several pixels, and their overlaps
  match only weakly: their placement is uncertain. Not tried: other Leica
  microscopes (the file's orientation flags were never set in these files;
  when they are, the orientation is worked out from the overlaps, which
  was tested only on synthetic tiles), tile scans that are time-lapses
  (the tiles are placed once, from the first timepoint), colour (RGB) tile
  scans, very large mosaics (hundreds of large tiles: the time to place
  them and the memory). Please look at the seams of your first stitched
  images.
- **Colour (RGB) CZI, ND2 and OIR images (0.17.2):** open as three
  channels (red, green, blue) like RGB LIFs; not tried on a real file.
- **OME-TIFF sets** made by microscopes (e.g. Viventis): tried on
  synthetic sets only.
- **Very large files** read into memory (tens of GB): only the memory
  check was tested, not reading such a file.
- **Fiji opening the TIFFs:** tested by people (see the end); whether
  that included TIFFs over 4 GB is not recorded.
- **Other programs reading the OME-Zarr crops** (Fiji with BigDataViewer
  or n5-viewer, QuPath, Imaris): only napari and Python's OME-Zarr library
  have read them.

# The Autocropper and time-lapses

- **Real time-lapses:** only a 2D movie (CZI, several hundred timepoints) has been
  cropped (0.17.1 review): in time, every 4th timepoint (read back
  identical to the source) and as a moving region (checked by the tool
  only). No real 3D time-lapse yet.
- **The Autocropper and splitting touching objects between seeds:**
  tested by people (see the end), and on synthetic objects by the
  automatic tests and scripted window runs. Not known yet: how long
  splitting takes on large images.
- **Outlines per timepoint on large data:** on a small synthetic
  time-lapse (78 MB, 8 timepoints) the fit took 4.5 s instead of 2.8 s and
  the crop took about as long as without outlines. How much slower it is on
  large data is not known yet.
- **A moving region with every n-th timepoint, as a TIFF crop, in the
  notebook and on the command line:** tested by the automatic tests only.
- **Timepoints in the Autocropper and the crop windows (0.26.0):** tried
  on synthetic time-lapses only (automatic tests and a scripted run of the
  window), not yet on real ones. How often a moving object is lost when
  only every n-th timepoint is searched depends on how far it moves
  between them: not measured yet.
- **Dropping an image onto the window, and the log file (0.26.0):** an
  image dragged from File Explorer onto the empty window opened in the
  tool, and the log recorded each step (tried by Matthew Benton on
  Windows, 15 December 2026). Dropping onto a window that already shows
  an image was tested by the automatic tests only (drops sent to the
  window as Qt events). Not yet dragged from Finder or a Linux file
  manager, and the log not yet tried on a Mac or Linux.

# The window of 0.24.0

The new crop windows, dragging a region's edges in 2D, the side views'
own resolution, the status bar and Settings in tabs were tried by
Matthew Benton on Windows, and by the automatic tests and scripted runs of
the real window on synthetic images (4 December 2026). Not yet:

- on a Mac or on BARD, and with a touchpad;
- **Like XY on large images over a network:** the amounts the views read
  were worked out from a real image's metadata (no pixels read), not
  timed;
- **a TIFF of the whole image** of a large OME-Zarr (tens of GB) at full
  resolution: the window asks before TIFFs over 4 GB, but writing one
  that large was not tried;
- **the status bar's values** on very large images over a network (they
  come from the level on screen, so nothing extra is read).
- **The launchers' stop without the environment `volume_cropper`**
  (0.24.0; until 0.23.6 they used `napari-env` instead): tested with a
  stand-in conda on Windows, `volume_cropper.sh` there under Git for
  Windows' bash; not yet with a real conda on a Mac, Linux or BARD.
- **The Autocropper's console error of 0.24.0** ("Length of values (2)
  does not match length of index (4)"; fixed in 0.24.1): the fix was
  tested by forcing the sequence the error showed, but what started that
  sequence on the computer where it appeared was not found, and the error has
  not been seen again since. If it comes back, please report it with the
  whole message.
- **Switching channels with *Focus* on XY (fixed in 0.24.1):** measured
  on a local image (level 0, 100 %): switching a channel on reads only
  what XY shows (about a quarter of the data before). Measured on the
  large 4-channel image on a network drive where the slowness was seen
  (10 December 2026, wired network, level 0, 100 %): switching a channel
  on takes about 0.2 s and reads nothing while its data are in the
  memory cache; after moving through z while it was off, about 2.4 s.
  Moving into the next block of planes of that file (64 planes deep)
  reads about 120 MB per channel shown. With all four views shown, a
  large image at level 0 still reads whole side planes per channel
  (*XZ and YZ resolution*: *Like XY*); a coarser level there reads much
  less.

# Other parts

- **Changing a region in the 3D view (0.20.0), and in the 2D views
  (0.24.0):** used with a mouse on Windows; not tried with a touchpad, on
  a Mac or on BARD (where 3D drawing goes over the network and may be
  slower).
- **Levels, the preview's projection and outlines in 3D (0.20.0) on large
  images:** timed on the synthetic demos only (there, Levels recomputes in
  under 0.1 s). How long they take on very large images over the network
  is not known yet.
- **The napari plugin:** tested on Windows only (installing, the menus,
  cropping layers; for 0.21.0 also a plugin installed from 0.20.0, which
  kept working after the update); not on Mac or BARD, and not by a person.
- **The notebook** (`examples/volume_cropper.ipynb`): run end to end for
  0.21.0 on the synthetic demo, on Windows (a crop and its TIFF, both
  checked); with 0.20.0 it was also used on the JupyterHub. (0.24.0 did
  not change the cropping code that the notebook and the command line
  use.)
- **The regions file in Excel:** reading and writing Excel's own CSV
  formats was tested; regions that move (the `track` column, the JSON file
  next to it) have not been opened and saved in Excel.
- **Very large crops:** with 0.20.0, four crops of real lightsheet images
  were written on a cluster (the largest about 0.5 TB uncompressed, in
  under half an hour), all checked OK by the tool. Not tried
  yet: very large crops saved as TIFF, or zipped (0.21.0).
- **Slow networks:** speeds were measured over Wi-Fi only; a network cable
  is expected to be faster.

# What has been tested

Tested by people (reported by Matthew Benton, 27 November 2026): the
tool on a real Mac and on BARD (EMBL's remote desktop) with a graphics
card, and on Windows by two people; zipped OME-Zarr (`.zip`); Fiji
opening the TIFF crops; the Autocropper, including splitting touching
objects between seeds.

BARD without a graphics card: up to 0.23.2 the window crashed as soon
as it drew (found by Matthew Benton on 27 November 2026). With 0.23.3's
fix, napari drew a synthetic volume and points there in 2D and 3D
(`dev/bard_gl_test.sh`, run by Matthew Benton), and the window,
started on the demo image, ran without any error (30 November 2026).

Used on real data: OME-Zarr 0.5 lightsheet images of fixed samples (opening,
crop regions, outlines, crops checked voxel by voxel at several levels), an
OME-Zarr 0.4 image (crops identical to the source at every level), and LIF
and CZI files (calibration identical to Fiji's Bio-Formats, and the parts
read identical to the reading library's own).
