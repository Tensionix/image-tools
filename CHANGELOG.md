# Changelog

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
