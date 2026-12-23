# Audion Image Tools - User Guide

**Contents**

- [Purpose](#purpose)
- [Quick Route](#quick-route)
- [The Window](#the-window)
- [Source and Target](#source-and-target)
- [Sections](#sections)
- [Service Buttons of the Header](#service-buttons-of-the-header)
- [Threads and Memory](#threads-and-memory)
- [Main Folders](#main-folders)
- [The Console Command](#the-console-command)
- [Before Release](#before-release)
- [PDF · Create raster PDF](#pdf--create-raster-pdf)
- [CAD · DWG TrueView](#cad--dwg-trueview)
- [MapInfo](#mapinfo)

This is the English companion to `USER_GUIDE_RU.md`.

## Purpose

The Windows build includes its own .NET runtime and PowerShell engine. Normal operations require neither the .NET SDK nor an installed PowerShell 7. Custom CIM commands in the embedded console need PowerShell 7 installed for all users. For WOR export see MapInfo below.

Audion Image Tools is a portable program for batch work on images, PDF, and the pictures inside DOCX, PPTX and PDF documents: conversion, PDF pages, images to PDF and pictures out of PDF, turning and cropping, size, DPI without touching pixels, colour profiles and correction, metadata, printable sheets, contact sheets, and the resolution and weight of the pictures in documents.

`Start.exe` opens the window. Every button of the window is a run of the console command `image_cli.cmd` with the same settings; the same work can be done from a console (see "The console command").

## Quick Route

1. Open `Start.exe`.
2. Put files into `input\`, or choose a folder (or one file) in the `SOURCE` row.
3. Choose a section in the row under the header, then an operation - a large button on the page of the section.
4. Check `SOURCE`, `TARGET` and the fields of the form; for an operation with a preview, look at what it makes of the first picture.
5. Press the run button at the head of the form. The operations of the `Quick` block run at once, without a form.
6. Follow the journal on the right; take the result from `TARGET`.

Until `SOURCE` and `TARGET` are chosen, an operation reads `input\` and writes into its own subfolder of `output\`.

## The Window

**Header.** On the left - the name and the version, and the badges of what the engine can do on this machine (`HEIC`, `AVIF`, `RAW`, `WORD`, `POWERPOINT`). On the right - `THREADS` (how many pictures are processed at once), the service buttons `FORMATS`, `PROJECT INFO`, `DOCTOR`, the language `RU`/`EN`, the theme (Audion Code Dark, Audion Vault Dark, Audion Dark, Audion Light), `SETTINGS` (colours, fonts and sizes of the window) and `ABOUT`. The language and the theme change without a restart.

**Sections.** The row under the header holds `CONVERT`, `PDF`, `TRANSFORM`, `CROP`, `SIZE`, `DPI`, `COLOUR`, `PHOTO SHEET` and `SHEETS AND MARKS`. Under the name of a section - a line of what it holds.

**A page.** The operations of a section are the large buttons at the top of its page. An operation with settings opens a form; its run button stands at the right of the head of the form, next to the return of the fields to their defaults. The operations over documents wear a frame of their own and the marks of the formats they take: Word - DOCX, PowerPoint - PPTX, Acrobat - PDF. The `Quick` block at the bottom of the page holds the operations of the section without settings: one press - one run.

**Fields.** A choice of a few is a row of switch buttons; several formats - ticks; numbers - fields with arrows; smooth values (brightness, contrast, saturation) - sliders, their track painted in what the slider does. An own colour is set by a swatch, R, G, B sliders and fields. The rarely needed fields stand under `Advanced`, in sight. Short captions are explained by tooltips.

**Preview.** The operations that are hard to set blind (colour, size, turning and cropping, cutting, watermark) show a preview frame under the form: `Before`, `After` or `Side by side`. It shows what the operation will make of one picture of the source, on a smaller copy; the arrows step through the pictures of the source. The picture is made again a moment after a field stops changing.

**The right column.** At the top - `SOURCE` and `TARGET` (see below). Under them, after a check of documents, the `RESULT` card: the total, the table, the report and its folder. Below - the `JOURNAL` with `LOGS` (the folder of the logs), `REPORT` (the folder of the reports), `CONFIG` (the folder of the settings), copy, clear, and the journal over the whole window. The column is widened by dragging its edge.

**The journal.** The lines of an operation come in their colours: what went - green, what asks for a look - amber, an error - red, service lines - quiet. The start and the end of every run is a bold `=====` line. A batch of many files writes no line for every file: at the bottom of the journal goes one live line - the share done, how many are done and how many there are, the speed, the time left (ETA) and the file, each in its own colour. A file that went wrong stays in the journal as a line with its details. Every line of every file is in the log of the operation in `logs\`.

**The status line.** At the bottom of the window: what the window is doing, the bar of the run under the journal across its whole width, the time of the run and `STOP`. `STOP` asks the operation to stop at its next safe point; a second press a few seconds later ends it at once. Every result - a picture, a PDF, a copy of a document - is written beside its place and takes the place only whole: the file being written when the run stops does not spoil the earlier result of the same name.

## Source and Target

- `SOURCE` is a folder or one file. `TARGET` is the folder of the result. A path can be typed (Enter takes it) or chosen by a button.
- Each row has: choose a folder, for the source - choose one file, earlier paths, pin the path, open in Explorer.
- `RESET` returns both paths to the folders of the program, `input\` and `output\`. The history of paths is cleared, the pinned ones stay, no file is touched.
- `LIST` writes into the journal what lies in the source, with its subfolders.
- `TO SOURCE` prepares the results for the next operation. **Use it only with working copies.** Once you confirm, the program deletes everything in the source folder, including subfolders and files that were never processed. It then moves everything from the target folder into the source folder, leaving the target folder empty. This command requires a folder as the source.
- `CLEAR` deletes the contents of the source, the target or both. The folders themselves remain in place.

**Check the paths in the confirmation dialog before deleting anything.** Both commands use the Recycle Bin when available. On drives without a Recycle Bin, deletion is permanent. If the files exceed the available space in the Recycle Bin, Windows may ask you to confirm permanent deletion separately.

The program normally preserves the source folder structure in the target. Choose separate folders with neither inside the other, including through links. The **Trim → PDF per folder** preset writes all PDFs directly to the target. Only this preset allows the source's parent folder or drive root as the target.

## Sections

### CONVERT

`Convert images` turns a folder into one or several formats: `JPG`, `PNG`, `TIFF`, `WebP`, `AVIF`, `HEIF`, `HEIC`, `ICO`. With several formats the result is laid out into a subfolder per format. For JPG and the compact formats - quality `60%`, `75%`, `90%` and an exact field `1..100` (`83` by default). For `JPG`, `PNG` and `TIFF` a DPI can be written without touching pixels. `Background under transparency` - `White`, `Black` or `Custom`: it fills what is transparent where the format keeps no transparency. `Metadata`: `DPI + color`, `Preserve all`, `Strip all`. `ICO` writes every size of an icon Windows asks for into one file.

Quick operations:

- `JPG 75% quality`, `PNG`, `Grayscale PNG`.
- `2160p JPG 90% quality` - to UHD `3840x2160` with a centre crop. When the source is smaller than UHD and is enlarged, a gentle `Unsharp Mask` follows Lanczos.
- `16:9 JPG 90% quality` - a crop to 16:9.

`Animation from frames` puts the pictures of a folder into one GIF, WebP or APNG in the order of their names (2 before 10). The pauses come from `frames.json` when `Split into frames` left one, or from a frame rate.

### PDF

- **Trim → PDF per folder**. Choose an image folder or a collection of folders and a destination. Run the preset to trim solid margins exactly to the frame, then assemble pages in numeric order (1, 2, 10). Each folder containing images produces a lossless PDF named after the folder, with the original page densities. You can save the PDFs beside the source folder. Duplicate names receive a numeric suffix. An unreadable page prevents publication of that folder's PDF while other folders continue.

- `Images to PDF` offers `All images into one PDF`, `One PDF per image`, and `Separate PDFs by folder`. Choose `PNG lossless` or JPG 75/90 %. `Do not change DPI` sizes pages using the source DPI. `PDF DPI` sets the physical page size using the chosen resolution.
- `PDF export` - pages through their embedded rasters or rendered at a DPI (up to 1200).
- `Extract embedded` - the embedded raster objects in their own format or in chosen formats, into one folder or into folders named after the PDF; a TIFF can be written beside a PNG.
- `Turn pages` - turns the named pages (`1-3, 7`). The page is not redrawn: text stays text, pictures keep every pixel.
- `Merge PDF` - every PDF of the source into one file, in the order of their names; pages move as they are.
- `Split PDF` - one page each, N pages each, or by ranges; the files are named `name_001.pdf`, `name_002.pdf`.
- `Check DPI` - the table of the pictures of every PDF: pixels, size on the page, resolution, and the total "how many below the threshold". The PDF is not changed. The table is in the `RESULT` card and in the report (CSV and Markdown).
- `Raise to DPI` - a copy of the PDF with its pictures at the threshold or above; the pages, the text and the place of every picture stay.
- `Lighter pictures` - a copy of the PDF with lighter pictures: what is above the target resolution gets fewer pixels and is written as JPEG.
- `Watermark` - a line of text across every page along its diagonal, half transparent; it is written as text over the page.
- `Extract from DOCX and PPTX` - the pictures of documents as they are stored, into a folder named after the document.
- Quick `No PDF properties` - a copy without author, title, producer, dates and XMP.

Every copy of a PDF is checked (pages, text, the place of the pictures) before it is called done. A PDF with a signature or encryption is not changed and is named. A copy of a document is written beside its place and takes the place only whole: a `STOP` in the middle of the writing leaves the copy before it as it was.

### TRANSFORM

- `Turn by angle` - any angle with fractions of a degree; the canvas grows, stays, or the corners of the fill are cut.
- `Margins` - margins around a picture in millimetres of a chosen colour; millimetres are counted by the density of the picture, or by the DPI of the form when it has none.
- `Split...` - strips or a grid of rectangles, up to 100 parts: `name_01.png`, `name_02.png` and so on.
- `Split into frames` - a picture of several frames (a multi-page TIFF, an animated GIF, WebP or APNG, MPO) into lossless PNG frames, in a folder of its name; an animation leaves `frames.json` with its pauses.

Quick operations: `90° clockwise`, `90° counter-clockwise`, `Turn 180°`, `Mirror left-right`, `Mirror top-bottom`. A JPEG is turned without loss (jpegtran) when its sides are whole numbers of its JPEG blocks; otherwise it is written again at quality 95, and the journal names it.

The Full archive includes `jpegtran`. When building from source, use 7-Zip to extract it. Setup checks standard 7-Zip and PeaZip locations, the program’s Tools folder, a neighbouring Audion Disk Tools installation and PATH. To override detection, set `AUDION_7ZIP` to the absolute path of `7z.exe`. To repair the installation, run `install\launcher-tools-update_jpegtran.cmd` followed by `install\verify_portable_env.cmd`.

### CROP

- `Trim border` samples the background from the top-left pixel and keeps the bounding box of all pixels that differ from it by more than the tolerance in any RGB channel.
- `Smart crop white` finds the same bounding box using pure white (`RGB 255, 255, 255`) as the background colour.

`Safety margin, mm = 0` crops to the detected rectangle. A larger value keeps some of the original background based on the image DPI, with a fallback of 300 DPI. A PDF can be built after cropping with `Embedded PNG` for lossless output or `Embedded JPG 75%` for a smaller file.

### SIZE

- `File size` - smaller or larger by a percent (up to 400 %), or the largest percent that fits a target file size in MB.
- `Fit to screen` - 1080p, 1440p or 2160p: `Crop` fills the frame and cuts the rest, `Contain` keeps the whole picture, `Pad` adds a background up to the target size, `By height` and `By width` bring one side to the target and keep the proportions.
- `Fit aspect` - 16:9, A4 or A3 in the same modes.
- `Exact size` - an exact width and height in pixels: fit, fit with margins (white, black, transparent or of an own colour), fill with a crop, or stretch.
- `Shrink in documents` - the pictures of DOCX and PPTX to a limit (`1920 × 1080`, `2560 × 1440`, `3840 × 2160` or own) and recompressed. In HARD a PNG becomes a JPEG unless it is lighter than `Keep PNG under, KB`, would come out heavier as a JPEG, or is transparent: coats of arms, signs and pictograms stay PNG. SAFE touches JPEGs only. A signed DOCX or PPTX is not changed: its signature would break.
- `Document to a file size` - every DOCX and PPTX under a size in megabytes; the limit is lowered step by step, and a document that does not fit is named.

Quick operations: `A4 → A3 · 141%`, `×2`, `×3` - enlarged with the written density kept, so the print comes out as many times larger too.

Algorithms:

- `Lanczos` - the best for photos and soft scans; on PNG maps it can make halos and heavier files.
- `Bicubic` - a soft compromise for photos and JPG.
- `Box` - a dry average for maps, plans and screenshots: fewer halos, lighter PNG.
- `Nearest` - makes no new colours and often the lightest PNG, but diagonals and thin text turn into steps.

In `Fit`, `Target MB` is a limit for every file; a normal result is about `0.8-1.0` of the target. The percent of the scale is chosen, not the JPG quality.

### DPI

- `Fit to roll` - the DPI for a physical side in millimetres; pixels stay.
- `DPI only for roll` - a DPI written without touching pixels.
- `Check DPI` - for DOCX, PPTX and PDF: a line for every placed picture - pixels, the size of the placement, the resolution and the number the picture states of itself - and the total "how many below the threshold". The documents are not changed; the table is in the `RESULT` card and in the report.
- `Raise to DPI` - a copy of the document with its pictures at the threshold or above. Only the pictures change: the text, the pages, the place and size of the placements stay. Word and PowerPoint are told not to compress the pictures back.

In Fit to roll and DPI, select one or more of JPG, PNG and TIFF. When several formats are selected, each gets its own subfolder. A single format goes directly into the Target.

### COLOUR

- `Normalize profile` - keep the profile, or bring the result to `sRGB` (`sRGB 2014` of color.org or Pillow's built-in) or `CMYK` (`Photoshop5DefaultCMYK.icc` or `CoatedFOGRA39.icc`); output formats, quality and metadata.
- `Correction` - auto levels (per channel or with the tone), brightness, contrast, saturation, gamma, tone (`Black and white`, `Sepia`, a `Tint` of an own colour), inverse, white to transparent. Transparency is kept; a JPEG whose white became transparent is written as PNG.
- `PNG 256 colours` - a PNG of at most the chosen number of colours: drawings, plans, maps and screenshots become many times lighter with no visible difference.
- `Profile in documents` - the pictures of DOCX and PPTX in sRGB or CMYK, with an ICC profile inside the picture or without.

Quick operations:

- `No EXIF and GPS` - a copy of every JPEG, PNG and WebP without EXIF (GPS, camera, date, thumbnail), XMP, IPTC and comments. The picture is not written again: the copy gives the same pixels, and that is checked; the profile, the density and the orientation of the photo stay.
- `Auto levels` - levels stretched per channel: the dullness of a scan and a colour cast go.
- `PNG 256` - a PNG of 256 colours without dithering.

### PHOTO SHEET

- `Paper saver` - a dense layout in rows without gaps.
- `Cut-lines` - grouped by similar height, with a `cut_plan.txt`.

Common settings: sheet width in mm, final DPI, reading subfolders, background, format and quality. Source pixels are not resampled: the width and the DPI describe the final sheet. When the chosen DPI is too low for the source pixels at that width, the DPI of the sheet is raised, and the report names it.

### SHEETS AND MARKS

- `Tile sheet` - one picture across A5, A4, A3 or a roll of a given width. Sizes `As is`, `By width`, `By height`, `Document 40x30`, `Document 60x40`; frame, margins and gap in millimetres.
- `Watermark` - a horizontal caption in a corner or a diagonal protective line.
- `Contact sheet` - a grid of thumbnails of a folder: a caption with the name, a `px | cm | DPI` line and the weight in KB. A thumbnail shows the whole picture; without a DPI, centimetres are counted at 300 dpi, and the caption says so.

Watermark:

- `Corner` - a tidy technical caption: a date, an author, a draft status; `Corner font size` works here only.
- `Diagonal protective` - text across the whole picture; `Diagonal coverage, %` sets the length of the caption against the diagonal (60 % suits short words like `COPY`).
- `Opacity` - `0..255`; `64` by default, about 25 % opaque. For red or black text start at `64-96`, for light text on a dark ground - at `96-128`.
- `Color` - `Red`, `Black`, `White`, `Yellow`, `Gray`, `Blue` or `Custom RGB` (R, G, B from 0 to 255).

## Service Buttons of the Header

- `FORMATS` - which formats and adapters this machine has.
- `PROJECT INFO` - the paths of the program and its environment.
- `DOCTOR` - a check of Python and the packages of the engine.

They use neither `SOURCE` nor `TARGET`.

## Threads and Memory

`THREADS` in the header is how many independent pictures are processed at once. It helps on batches, but large maps, TIFF and PDF rendering and PNG output take much more memory than the file on disk: every thread may open one more heavy picture.

- `16 GB RAM` - `1-2` threads.
- `32 GB RAM` - usually `4`.
- `64 GB RAM` - `8-12` after checking the peak memory.
- `128 GB+ RAM` - `16+` can be tried while watching the memory.

## Main Folders

- `App\` - the window and the PowerShell the program carries.
- `input\` - default sources.
- `output\` - default results.
- `logs\` - the log of every operation.
- `report\` - the reports of checks.
- `workspace\` - temporary working area.
- `config\` - the operations, the layout of the window, defaults, ICC profiles.
- `docs\` - documentation.
- `system_core\` - the engine and the console command.
- `runtime\`, `wheelhouse\`, `install\download\` - the portable environment and build files.

## The Console Command

Every operation of the window runs from a console too, with the same fields:

```bat
image_cli.cmd describe
image_cli.cmd run --operation downscale_percent --set scale_mode=custom --set custom_percent=75
image_cli.cmd run --operation convert_images --source D:\Photos --target D:\Out --set to=jpg,png
```

In Visualize, expand **Per-file settings**, enter a path relative to the step's input folder and choose **Add file**. Override just the values you need. Reset restores a shared value. Removing the override leaves the file in the queue.

In chat plans, put `file_params` beside the step parameters. Use unquoted JSON booleans. For `downscale_percent`, `plotter_size`, `plotter_dpi_only`, `split_half` and `rotate_angle`, supply shared values with `--params` or `--set`. Pass the differences as JSON with `--file-params`. For the two plotter operations, `to` accepts a format or a list.

```json
{
  "Sheet 01.png": { "scale_mode": "percent-25" },
  "Details/Sheet 02.png": { "scale_mode": "custom", "custom_percent": 40, "to": "jpg" }
}
```

`describe` prints every section, operation and field as JSON. Exit codes: `0` done, `1` failed, `130` stopped, `2` a wrong call - and then nothing is run. At every start the journal of the window writes the line that repeats the same operation from a console.

The engine can be called directly as well:

```bat
runtime\python.exe system_core\main.py plotter-size --input input --output output\plotter_roll_fit --to png --side short --target-mm 900
runtime\python.exe system_core\main.py plotter-dpi-only --input input --output output\plotter_dpi_only --to png --dpi 300
runtime\python.exe system_core\main.py smart-crop-white --input input --output output\smart_crop_white --to png --tolerance 10 --safety-margin-mm 0
runtime\python.exe system_core\main.py images-to-pdf --input input --output output\images --bundle files --mode lossless
```

## Before Release

Run the interactive cleanup:

```bat
cleanup_project.cmd
```

It asks `Y/N/Q`. `Y` clears working results, the portable environment, wheelhouse, downloaded archives, caches and temporary files. The window `App\`, the source scripts, folders, documentation, licenses and settings stay.

## PDF · Create raster PDF

Choose a PDF or folder and a separate destination. Select 150, 200 (default), 300 or 600 DPI. Autodesk is optional. The operation renders default visibility into lossless RGB while retaining paper dimensions, margins, rotation and page order. Hidden layers stay hidden. Text becomes pixels and file size can increase. Signed and encrypted PDFs are refused. Existing files are protected.

## CAD · DWG TrueView

Open **CAD** to the right of **MapInfo**. Choose the source bar, a list of DWG files or folders. Paste one path per line from Explorer with Ctrl+V. Quoted paths work. Folder mode searches subfolders and groups results by source folder by default. Use a separate output folder.

**Show plan** reads layouts locally without starting TrueView. Review the selected sheets, dimensions and the JSON report for skipped items. **Framed sheets** uses a heuristic based on borders, title blocks, viewports and inserts. Use **All layouts** or **By name** to override selection. Enter one exact name per line in output order. Model space is excluded.

**Export** defaults to vector PDF without layer controls. Select any combination of output formats. The PDF, PDF_LAYERS, PNG, TIFF, JPG and RASTER_PDF directories keep them separate.

- **Vector PDF without layers** keeps the vector geometry supported by TrueView. Embedded images can remain raster.
- **PDF with layers** requests layer controls from TrueView. With other formats it needs a second publishing pass. Missing layer data triggers an error.
- Selecting PNG, lossless TIFF, JPG or **Lossless raster PDF** reveals the shared raster resolution. Choose 150, 200, 300 (default), 400 or 600 DPI. JPG has a separate quality setting.
- Raster PDF stores the rendered page without additional compression loss. Text and lines become pixels. Higher DPI needs more memory.

The default is one file per sheet. One sheet takes the DWG name. Multiple sheets take their layout names in a drawing folder. **Per DWG** creates one multipage document per selected PDF format. **One volume per PDF format** collects all drawings in file and layout order into Collection.pdf under each PDF format directory. A failed drawing blocks the volume. PNG, TIFF and JPG remain individual images. Existing output files are protected.

Check text and symbols when skipping missing SHX files. Review warnings for unavailable references, paper size changes and any TrueView dialogs. Check the scale before printing.

```cmd
image_cli.cmd run --operation cad_export --source "D:\DWG" --target "D:\Export" --set to=pdf,png,jpg --set raster_dpi=300
```

### Viewer selection

In **SETTINGS → CAD · DWG TrueView**, paste the program path on the left or click
**Choose TrueView…** on the right. Select **dwgviewr.exe** for an installed copy
or **DWGTrueView.exe** for a portable copy. Any folder name works.
Hover over the field to see the full path.

Image Tools remembers the path and reads the version from the EXE without running it.
The badge does not verify authenticity. Choose the file again if it moves.
Cancel keeps your previous path. Clear the field and reopen SETTINGS to restore automatic detection.

With no saved path, Image Tools first looks for **DWGTrueView.exe** in **Autodesk DWG TrueView 2025**
beside the Image Tools folder. When a portable copy is found, the field shows its full path and
the badge shows its version. You can move both folders together. If no portable copy is found,
Image Tools checks Windows for installed versions.

**Find in Windows** repeats the search in the registry and Autodesk folders.
Click a result to select its version and path. Your current choice is kept until you select another.

### DWG TrueView 2025 · .NET check

**Check .NET** looks for the system .NET Desktop Runtime 8 x64.
If it is missing and WinGet is available, select **Install via WinGet**.
Windows may ask for administrator rights. Check again after installation.
Use `image_cli.cmd trueview-runtime` to check from the console and
`image_cli.cmd trueview-runtime --install` to install the missing runtime.
This check does not cover Autodesk resources or SHX fonts.

### DWG TrueView 2025 · Download

Enter a folder or browse for one in the separate download card.
Leave the field empty to use **Autodesk DWG TrueView 2025** beside the Image Tools folder.
The download folder is independent of the executable path.

- **Download from Autodesk** retrieves both files (EXE and 7z) for Windows x64 in English.
  Image Tools checks their formats and the EXE signature before saving the pair. Setup does not start.
- **Autodesk website** opens the viewer page. If Autodesk returns HTTP 403, check which versions
  are available on that page. It may no longer offer the 2025 release.
- **Use your ZIP…** extracts only **DWGTrueView.exe** from the root of your own archive.
  Only use a trusted archive. Image Tools does not verify its publisher, extract other files
  or run the executable.

Existing files are preserved. Choose a different folder if a name is already in use.
Use **STOP** to cancel. **Open folder** becomes available after a successful transfer.
TrueView is not bundled with Image Tools.

To download into a custom folder from the command line, run

    image_cli.cmd trueview-download --target "D:\Install\TrueView 2025"

Omit --target to use the default folder. For a local ZIP add --archive "D:\Install\TrueView.zip".

## MapInfo

### Multiple layouts in a WOR

**All layouts in each WOR** is off by default. An empty layout selection exports the first layout of each workspace. Enter numbers such as `1, 3` to select specific layouts.

Turn the switch on to export all layouts in workspace order, including test layouts. The layout number and queue order fields are hidden. Choose fixed DPI for the same resolution throughout the project. The default creates one file per layout in each selected format. PDF grouping is independent.

Single-layout files keep the workspace name. Other files use `Workspace_Layout title`. Missing titles use the layout number. Invalid filename characters are replaced and duplicate names get a suffix. Review the plan before publishing.

```cmd
image_cli.cmd run --operation mapinfo_export --source "D:\WOR" --target "D:\Export" --set all_layouts=true --set native_dpi_mode=fixed --set native_dpi=300 --set to=pdf_screen,png
```

#### Asking in chat

With the Image Tools skill enabled, type a request directly in chat. Replace the sample paths with your own.

- “Count all layouts in each WOR under D:\WOR, including subfolders. Give me a breakdown by file and a total. Skip the export.”
- “Export every layout in every WOR in D:\WOR. Save a separate screen PDF and PNG for each layout in D:\Export.”
- “Export all villages in D:\WOR\Zoning.wor as separate print PDFs to D:\Export.”
- “Export every route section in D:\WOR\Power.wor as PNG to D:\Export. Use a fixed 150 DPI for every sheet.”

“All WOR files” selects the first layout in each file by default. Ask for “all layouts in every WOR” to include every sheet.

### Choosing a WOR export mode

Open **MapInfo → Workspaces and PNG**. Use classic MapInfo 15 WOR reports with layout coordinates in inches, or start with existing PNG sheets. WOR export requires MapInfo Professional 15 on Windows, 32-bit PowerShell and MapInfo PDF Printer Version 15.0 calibrated for A4. PNG processing needs none of these. WorkspaceImage is not used.

1. Folder list is selected by default. Paste folder paths from Explorer, one per line, or switch to File list for specific files. Include subfolders only when needed. Keep each job in its own output folder outside the input tree. Preview and export open the selected WOR files without a separate confirmation. These files can contain MapBasic commands.
2. Check the list, select the reports and layout numbers, and arrange them in output order. Export is selected by default. Choose **Plan** for an optional review before exporting.
3. Choose **Extended export with stitching** for large sheets at a specific DPI. **Auto** keeps the requested DPI and splits large reports into tiles up to 19,500 pixels per side. You can also force whole sheets or tiles.
4. **Standard MapInfo export** with **Adaptive** DPI is the default. It produces a single image per report. **Adaptive** tries 300, 200, 150, 125 and 100 DPI in order. The upper limit is 300 DPI even for small layouts. The export window includes the last full page of the zero-margin A4 grid. If either side still exceeds 20,000 pixels at 100 DPI, the engine picks the highest fitting integer from 99 down to 50 DPI. After a memory failure or crash it retries the sheet at a lower setting within 240 megapixels. Switch to extended mode if none fits.
5. For uniform resolution, choose **Fixed** in standard mode. Start at 150 DPI, select another preset or enter 50–1200 DPI. A single oversized sheet blocks the queue. Memory failures stop the job without silently reducing the resolution.
6. Preview a proof, check the frame, legend and scale, then export. The crop picker applies the same coordinates to the selected sheets. Wait until the log confirms all source PNGs are complete before editing inputs.

**Line styles.** MinEco 65 is selected for the whole queue by default. Auto follows PathXmlClassifier in the nearest ProjectOptions.ini while searching up the directory tree. The fallback is MinEco 65. A missing library blocks export. Close MapInfo while the program switches and restores PEN files. If MAPINFOW.PEN.audion-backup exists after an interruption, inspect the active file before restoring. MapInfo transparency handling is off by default. Transparent raster ROP and True Color are on.

Run 1–8 reports in parallel with the same PEN library. The default is one below 32 GB RAM, two from 32 GB and four from 64 GB. Page order is preserved. Verified reuse checks the WOR, settings, PEN, table sizes and modification times, and tile hashes. Disable reuse after changing fonts, printer drivers or linked rasters. Stitching verifies overlapping pixels and stops if no matching seam exists. Inspect the result before printing.

**FGIS TP.** In standard mode only, the 300 DPI option changes metadata without resampling. A 150 DPI sheet then prints at half the width and height. Leave this off for true scale. Roll and explicit format DPI settings take precedence. The independent validation option checks each encoded file against 200,000,000 bytes inclusive and 300 DPI within 0.05 on both axes, on every PDF page. Missing DPI causes a warning. Check the badge and report for results. Validation changes no files and covers only those two requirements.

**Outputs.** Use one folder per format. Each sheet gets a PNG and a separate screen PDF with JPEG quality 83 by default. PDF grouping can also combine sheets by folder or into one document. Print PDF is lossless. Matching JPEG settings allow reuse. More formats include TIFF, WebP, AVIF, HEIC, HEIF and ICO. Intermediate PNGs are temporary when PNG output is off. See report for results and workspace/mapinfo for tiles.

### Sheet cropping

Smart white crop runs on the entire stitched sheet or input PNG. The default tolerance of 10 treats RGB channels of 245 or higher as white. The margin starts at 0 mm. Transparency is retained and evaluated against white. Reduce tolerance to zero for pale borders, or choose corner colour for a solid tinted background. Manual X, Y, width and height in pixels on the original proof override automatic cropping. Turn off **Trim to outer frame** to retain the whole page. An empty crop blocks processing.

### Rectangles and grid

Enter one rectangle per line in centimetres, for example `2.5; 1; 21; 29.7`. The first two values are offsets from the left and top after cropping, followed by width and height. Use a dot or comma for decimals. Switch to pixels when needed and check the report. Coordinates use the source DPI before resizing. Adjacent rectangles share the same rounded boundary. **Strips and grid** starts with two columns and one row.
