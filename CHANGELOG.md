# Changelog

## 3.29.1 — 2026-12-29

- Fix MapInfo export of layouts containing Create Region polygons. Validate contour sizes, shift vertices and label centers together for tiled exports, and keep off-page points and rectangles out of sheet measurements.

## 3.29.0 — 2026-12-23

- Add opt-in layered PDF, lossless TIFF and queue-wide PDF volumes to CAD. Render existing PDFs to lossless raster PDFs without Autodesk, preserving page geometry.

## 3.28.0 — 2026-12-23

- Bring CAD publishing, high-resolution PDF rendering and multi-layout MapInfo export together in the desktop app, CLI and Skill/Visualize. Adaptive MapInfo export uses the 20,000 px limit on each side of the export window, including the full last page of the A4 grid.

## 3.27.0 — 2026-12-23

- Keep adaptive MapInfo export capped at 300 DPI per layout. If 100 DPI exceeds the 20,000 px limit with the A4 grid, use the highest fitting whole DPI down to 50. Fixed and extended export settings stay unchanged.

## 3.26.0 — 2026-12-23

- Add a Visualize example for exporting every WOR layout to individual PDF and PNG files, with matching chat examples in the project skill.
- Add an opt-in **All layouts in each WOR** switch in MapInfo, CLI and Visualize. An empty layout selection now exports only the first layout by default. Use `all_layouts=true` to restore the previous all-layout behaviour. Files from multi-layout workspaces use the workspace name followed by an underscore and the layout title.

## 3.25.0 — 2026-12-23

- Add CAD after MapInfo in the window, CLI and action tree. Inspect DWG layouts locally, publish PDFs without layer controls through TrueView and render PNG, JPEG or raster PDF copies.

## 3.24.0 — 2026-12-23

- Render large PDF pages in overlapping tiles to prevent blank PNG and JPEG exports on high-resolution CAD sheets.

- Check the system .NET Desktop Runtime 8 x64 for DWG TrueView 2025 in SETTINGS and offer WinGet installation when missing. The trueview-runtime CLI command only installs on explicit request.

## 3.23.0 — 2026-12-23

- Discover installed DWG TrueView versions in Windows and offer them alongside manual selection of a portable executable. Keep the saved choice until the user selects a replacement.
- Detect DWGTrueView.exe in the sibling Autodesk DWG TrueView 2025 folder when no path is saved. Use this folder as the default download destination in the window and CLI.

## 3.22.0 — 2026-12-23

- Add a persistent DWG TrueView executable path and native file picker in SETTINGS. Read the version badge from local file metadata without launching the viewer. Keep the download destination separate.

## 3.21.0 — 2026-12-23

- Add a DWG TrueView 2025 download card in SETTINGS and the trueview-download CLI command. Save both Autodesk files together in a chosen folder or beside Image Tools, without installing or launching them.
- Allow local extraction of DWGTrueView.exe from the user's own ZIP. No third-party files are bundled.

## 3.20.3 — 2026-12-22

- Clarify in both languages that TO SOURCE clears the entire source folder before moving the contents of the target into it. Explain when deletion can be permanent and recommend using working copies. No change to the command or its tooltip.

## 3.20.2 — 2026-12-22

- Default to MinEco 65, folder input, native adaptive export up to 20,000 pixels, and a separate screen PDF for each PNG. Run the queue by default and keep preview, planning and multi-page PDFs available.
- Start MapInfo proof and export without a separate trust checkbox. Keep planning offline and continue checking unsupported workspace commands.
- Accept the retired trusted option in existing MapInfo CLI commands and JSON presets.

## 3.20.1 — 2026-12-22

- Restore lossless JPEG turns and mirroring for compatible JPEGs in the Full archive.
- Find 7-Zip in portable Audion Disk Tools, PeaZip and standard Windows installations during setup.
- Require a working jpegtran when verifying the release so that missing tools are reported before packaging.

## 3.20.0 — 2026-12-21

- Use Hairline Outline from one offline catalogue in the desktop window and Visualize. Keep the public icon keys, use both optical sizes, and preserve the original masks, fills and theme colours.
- Use 16 px section icons and 14 px compact icons with more space before the label. Keep standalone controls at their original size.
- Give quick actions their own operation icons alongside the lightning mark. Check the bundled artwork without requiring an external icon directory.
- Include the Hairline UI MIT notice in the catalogue and NOTICE.
- Distribute the combined application under AGPL-3.0-only. Preserve Apache-2.0 for Audion sources.
- Load PowerShell management infrastructure from the computer instead of redistributing Runtime.Win.
  The built-in workflow works without an installed SDK or PowerShell 7. Custom CIM queries in the
  embedded console require a machine-wide PowerShell 7 installation.
- Update System.Net.Http.WinHttpHandler in the bundled PowerShell host to 10.0.16 (GHSA-8965-ccpx-x224).

## 3.19.0 — 2026-12-21

- Expose per-file settings in Visualize for the five operations supporting CLI file overrides. Preserve overrides across plan export and reload.
- Accept MapInfo path arrays and integer DPI presets in saved plans, align legacy crop and region settings with the CLI, and reject quoted JSON booleans.
- Serialize TIFF resolution as ordinary numbers and validate the complete FGIS TP report before publication. Cover CLI and Skill parity with regression tests.

## 3.18.0 — 2026-12-21

- Add fixed DPI for a whole standard MapInfo export queue, initially 150 DPI. Keep adaptive selection as the standard mode default. Report all oversized device windows before launch and never lower a fixed DPI after a failure.
- Match the desktop and Visualize controls, tooltips and pill-shaped badges. Keep the existing toggle outlines.

## 3.17.1 — 2026-12-21

- Centre the MapInfo export settings button and chevron vertically with the line style picker and process count.

## 3.17.0 — 2026-12-21

- Share contextual help across the MapInfo desktop form and Visualize. Cover individual choices, controls, flags, badges and format settings, including scale changes and FGIS TP validation.

- Add standard whole-sheet export to MapInfo, with per-layout DPI selection up to 20,000 px per side. Retry only renderer memory failures or crashes at a lower DPI within 240 MP. Keep extended export and limit each tile to 19,500 px.
- Offer opt-in 300 DPI tagging for FGIS TP separately from output validation. Report render DPI and print scale. Align borderless status badges, show the process count next to line styles and display the four interpolation hints as a list.

## 3.16.0 — 2026-12-21

- Process up to eight compatible MapInfo layouts concurrently in isolated COM sessions. Keep one PEN profile per group and preserve delivery order.

## 3.15.0 — 2026-12-21

- Finish the entire WOR queue as lossless local PNGs first, even for JPEG-only and PDF-only delivery. Log the release of MapInfo inputs, then produce copies from the PNGs. Encode screen JPEGs in memory when no separate JPEG is requested.

- Resolve the MapInfo line library per WOR from ProjectOptions.ini. Add a line style dropdown, an effective style badge and three collapsible export settings to the desktop and action tree. Verify the PEN seen by MapInfo and isolate cached tiles by style and settings.
- Add optional per-file FGIS TP checks for 200,000,000 bytes and 300 DPI. Report results without resampling or changing compression.
- Support two-pixel bends in exact seam search and verified single-pixel steps on solid frame and fill edges. Reject unverified cuts.

## 3.14.0 — 2026-12-21

- Add smart white cropping to both MapInfo input modes. Apply it once after assembly with a default white tolerance of 10. Keep the corner-colour method, manual frame override and no-crop option.

## 3.13.0 — 2026-12-21

- Add the MapInfo section immediately after PDF with a shared job plan, ordered workspace and folder inputs, prepared PNG mode, independent derivatives, tiled export for supported classic layouts and checked seam assembly. This is a backward-compatible feature addition.
- Add resizable multi-line inputs and separate output groups for batch work. MapInfo shows screen PDF first, selects screen PDF (JPEG 83%) and PNG by default, and groups six additional formats under a disclosure button. Rectangular crops default to centimetres with pixel support for saved jobs.

## 3.12.0 — 2026-12-21

- Add a shared trim-to-frame and lossless PDF preset for the window, CLI and interactive action tree. Preserve source DPI and numeric page order in a separate, safely named PDF per folder.
- Remove the form close button and keep chat instructions available at any time.

## 3.11.0 — 2026-12-21

- Close and reopen the interactive action tree without losing the current plan. The skill accepts chat instructions at any point.

## 3.10.0 — 2026-12-21

- Preview PDF sheet size in millimetres and flag changes in print scale in the window and the action tree. Report sheet dimensions and scale for each adjusted page.

## 3.9.0 — 2026-12-21

- Set PDF print size from a target DPI without resampling. Correct PDF threshold comparisons near integer DPI.
- Show pixel and DPI effects in the window and the interactive action tree.

## 3.8.2 — 2026-12-14

- Clarify the Russian label for fitting individual images to a file size in megabytes.

## 3.8.0 — 2026-12-10

- Adjust the angle, canvas, fill and format for individual images in Turn by angle.

## 3.7.0 — 2026-12-10

- Set DPI, roll dimensions and split settings for individual source images from the preview.
- Show the calculated DPI and print dimensions in the preview of the two DPI operations.

## 3.6.0 — 2026-12-10

- Give individual source images their own settings in File size. Set them from the preview and run the folder as one batch.
- Accept source-relative file overrides through `image_cli.cmd run --file-params`.

## 3.5.0 — 2026-12-04

- Let users type or paste input and output paths next to the native folder-picker icons in the agent's action tree.

## 3.4.0 — 2026-12-04

- Choose input and output folders in the agent's action tree through the program's native Windows dialogs. Keep the selected steps and their settings when the tree reopens.

## 3.3.1 — 2026-12-04

- Open the custom input in the current action even when it already has a value or another step has pending settings.

## 3.3.0 — 2026-12-04

- Reorder processing steps with mouse, touch or arrow keys while keeping their settings and the active form.

## 3.2.1 — 2026-12-04

- Add section icons to the agent's action tree and align expand chevrons with the markers for adding and selecting actions.

## 3.2.0 — 2026-12-04

- Export JPG, PNG and TIFF together from Fit to roll and DPI in the app and agent's action tree. Keep single-format output directly in the Target.
- Clarify the Russian label for compressing embedded images in DOCX and PPTX.
- Explain how to combine steps, choose multiple conversion formats, and build PDFs from the same images in the agent's action tree.

## 3.1.2 — 2026-12-04

- Group DOCX and PPTX actions immediately after PDF in the agent's action tree, with image compression first.

## 3.1.1 — 2026-12-04

- Let users tap a selected action again to remove it directly from the action tree.
- Add a way back from an action's settings to the tree while keeping the processing plan.
- Clarify the label of the file-type selector.
- Accept the same whole-number dimensions in the action tree as on the command line.

## 3.1.0 — 2026-12-04

- Show an interactive action tree in supported agent chats using the installed program's catalogue. Let the user choose a sequence and send the selected settings back to the chat.

## 3.0.3 — 2026-12-04

- Put both crop operations in the top-level Crop section and move image and frame splitting into Transform.

## 3.0.2 — 2026-12-04

- Make the separate-PDF mode produce one PDF per source image, including images in the same folder. Keep one PDF per folder as a separate choice.

## 3.0.1 — 2026-10-29

The new logos of Audion and Tensionix, and quieter buttons in the dark themes.

- Show the new Audion logo in ABOUT, and the Tensionix logo in curves instead of the amber mark beside a typed name.
- Dim the filled main buttons of the cards in the dark themes to about half their brightness; the light theme keeps the full colours.

## 3.0.0 — 2026-10-14

The window is new, every operation can be run from a console, and the program now works on PDF pages and on the pictures inside documents.

- Replace the window: a native Windows window (C#, Avalonia) instead of NiceGUI in a pywebview frame. `Start.exe` opens `App\AudionImageTools.exe`; the window carries its own .NET, so nothing is installed. The console menus (`launcher_gui.cmd`, `launcher_project.cmd` and the rest), fzf, the portable PowerShell and the packages of the former window are gone; the environment holds only what the engine needs.
- Run any operation from a console through `image_cli.cmd`, with the same settings as the button: `describe` prints the sections, operations and fields as JSON, `run --operation ID [--source] [--target] [--set NAME=VALUE]` runs one. Exit codes: 0 done, 1 failed, 130 stopped, 2 a wrong call - refused before anything runs. The window writes the line it runs into its journal at every start.
- Lay the window out in nine sections under the header; an operation with settings is a form with its run button at the right of its head, the operations without settings stand in the block `Quick`, the rarely needed fields under `Advanced`, in sight. Four themes, Russian and English, switched without a restart.
- Show a preview for the operations that are hard to set blind - colour, size, turning and cropping, cutting, watermark: before, after, side by side, on one picture of the source, made again as a field changes.
- Show a batch as one live line under the journal - the share done, done and total, the speed, the time left and the file, each in its own colour - instead of a line for every file. A file that went wrong stays in the journal; every line is in the log of the operation. The bar of the run is as wide as the journal.
- PDF pages: turn chosen pages, merge PDFs in the natural order of their names, split by pages, by N pages or by ranges, clear the document properties. Pages are not redrawn; every copy is checked before it is called done; a signed or encrypted PDF is refused.
- The pictures inside documents: check their DPI in DOCX, PPTX and PDF, raise them to a threshold, shrink the pictures of a PDF, put a text watermark across its pages; shrink the pictures of DOCX and PPTX to a limit, fit a document under a size in MB, bring its pictures to sRGB or CMYK, take them out into a folder. A PNG under a size in KB - a coat of arms, a sign, a pictogram - stays PNG, and a transparent PNG keeps its transparency.
- Add `Exact size` (fit, pad, fill, stretch to a size in pixels), a scale up to 1000 %, `By height` and `By width` in `Fit to screen` and `Fit aspect`, and the quick `A4 → A3 · 141%`, `×2`, `×3` that keep the written density.
- Add `No EXIF and GPS`: the metadata taken out of JPEG, PNG and WebP without writing the picture again, its pixels checked.
- Add `Split into frames` for TIFF, GIF, WebP, APNG and MPO with the pauses kept, and `Animation from frames` into GIF, WebP or APNG.
- Add `Correction` (levels, brightness, contrast, saturation, gamma, grey, sepia, a tint of any colour, inverse, white to transparent), `PNG 256 colours`, and the quick `Auto levels` and `PNG 256`.
- Add ICO with every size of Windows, and a background of any colour for transparency.
- Refuse a Target that is the Source, lies inside it or holds it - judged by the folders the paths really lead to - before anything runs: the copies of a run could land on its originals.
- Write every result - a picture, a PDF, a copy of a document - beside its place and put it there whole: a STOP or a failure leaves the copy before it as it was, and a copy whose parts do not read back is not put in place. A signed DOCX, PPTX or PDF is refused by every operation that writes it.
- Mark the operations over documents with the marks of Word, PowerPoint and Acrobat - the formats each of them takes.
- Turn a JPEG by 90, 180 and 270 degrees without loss through jpegtran of libjpeg-turbo, when its sides are whole numbers of its blocks; the journal names a picture that is turned by its pixels.
