"""Localized help shared by the MapInfo desktop form and the action tree."""

FIELDS = {
    "kind_input": ("Выбери исходники. От этого зависят доступные параметры.", "Select the input type to show the applicable settings."),
    "source_mode": ("Вставь пути к папкам из Проводника, по одному на строку. Для отдельных WOR или PNG выбери «Список путей».", "Paste one folder path per line from Explorer. For individual WOR or PNG files, select File list."),
    "recursive": ("Искать WOR или PNG также во всех вложенных папках выбранных каталогов.", "Also search subfolders of the selected roots for WOR or PNG files."),
    "separate": ("Для каждой исходной папки создать свой раздел в приёмнике. Общий PDF останется единым.", "Group outputs by source folder. A combined PDF remains one file."),
    "all_layouts": ("Вывести все отчёты каждого WOR в порядке записи, включая тестовые. Для общего DPI выбери фиксированный режим. По умолчанию каждый отчёт получает отдельный файл.", "Export every layout of each WOR in workspace order, including test layouts. Choose fixed DPI for a common resolution. Each layout gets a separate file by default."),
    "layouts": ("Пусто — только первый отчёт каждого WOR. Для выборочного экспорта укажи номера, например 1, 3.", "Empty selects the first layout in each WOR. Enter numbers such as 1, 3 to select specific layouts."),
    "order": ("Номера из полного плана в нужном порядке. Например, 3, 1, 2. Пустое поле сохраняет всю очередь.", "Use sheet numbers from the full plan, e.g. 3, 1, 2. Leave empty for the full queue."),
    "action": ("При запуске программа выполнит очередь. Чтобы сначала проверить листы, DPI и пути, выбери «Проверить и показать план».", "Start runs the queue. Choose Plan to review layouts, DPI and destination paths first."),
    "resume": ("Повторно использовать проверенные участки после прерывания. При изменении таблиц, стиля или геометрии они выводятся заново.", "Reuse verified images after interruption. Changes to tables, style or geometry cause a fresh render."),
    "mapinfo_processes": ("Сколько отчётов одного стиля выводить одновременно, от 1 до 8. При нехватке памяти уменьши число. Порядок страниц сохранится.", "Process 1–8 layouts with the same line style concurrently. Lower the count if memory is tight. Page order is preserved."),
    "pen": ("По умолчанию для всех WOR выбран MinEco 65. «Авто · из проекта» подбирает стиль каждого WOR по ближайшему ProjectOptions.ini. Перед сменой библиотеки закрой MapInfo.", "MinEco 65 is the default for all workspaces. Auto selects a style for each WOR from the nearest ProjectOptions.ini. Close MapInfo before switching libraries."),
    "export_flags": ("Открой параметры прозрачности и цвета MapInfo. Обычная настройка — РОП и True Color включены.", "Expand transparency and colour settings. ROP and True Color are enabled by default."),
    "fgis_check": ("Проверить каждый готовый файл на 300 DPI и размер до 200 000 000 байт. Только отчёт. Сжатие и DPI остаются прежними.", "Report files over 200,000,000 bytes or with DPI other than 300. This check never changes a file."),
    "native_dpi_mode": ("Подбирать DPI для каждого отчёта или задать одно разрешение для всей очереди. Окно экспорта ограничено 20 000 пикселей по каждой стороне. Сетка A4 учитывает последнюю страницу целиком.", "Choose DPI per layout or set one value for the entire queue. The 20,000 px limit applies to each side of the export window, including the full last page of the A4 grid."),
    "native_dpi": ("Разрешение всех отчётов в MapInfo до обрезки и изменения метки DPI. Для проверки размеров запусти план.", "Render every layout at this DPI before cropping or retagging. Run a plan to check sizes."),
    "native_custom_dpi": ("Введи целое число от 50 до 1200 DPI для всех отчётов. При превышении 20 000 пикселей выбери расширенный экспорт.", "Enter a whole number from 50 to 1200 DPI for all layouts. Use extended export for windows larger than 20,000 px."),
    "native_label_300": ("Для ФГИС ТП сохранить пиксели и указать 300 DPI. При экспорте в 150 DPI печатный размер уменьшится вдвое. Для печати в масштабе оставь выключенным. Рулон и настройки форматов имеют приоритет.", "Tag unchanged pixels as 300 DPI. A 150 DPI sheet prints at half size. Leave off for scale printing. Roll width and explicit format DPI take precedence."),
    "export_dpi": ("Фактическое разрешение вывода MapInfo. Удвоение DPI даёт в четыре раза больше пикселей при том же размере листа.", "Actual render resolution. Doubling DPI quadruples the pixel count at the same print size."),
    "custom_dpi": ("Разрешение вывода от 50 до 1200 DPI. На больших листах высокий DPI увеличивает число фрагментов.", "Render at 50–1200 DPI. Higher values may require more tiles on large sheets."),
    "fallback_dpi": ("Используется только для PNG без метки. Укажи исходный DPI, чтобы сохранить масштаб и верно рассчитать вырезки в сантиметрах.", "Only used for untagged PNGs. Enter the original DPI for correct scale and cuts in centimetres."),
    "method": ("Авто подбирает вывод целиком или частями с сохранением выбранного DPI.", "Auto chooses a whole image or tiles while retaining render DPI."),
    "trim": ("После сборки листа убрать внешние поля до содержимого. Обрезка выполняется один раз, до всех вариантов и форматов.", "Trim outer margins once after assembly, before cuts and format conversion."),
    "trim_mode": ("Выбери, что считать полями. Белый фон подходит для большинства отчётов MapInfo.", "Choose the background to trim. White works for most MapInfo layouts."),
    "margin_mm": ("Сколько миллиметров оставить вокруг найденной рамки в пределах изображения. При 0 обрезка идёт по краю.", "Keep this many millimetres around detected content, within the original image. Zero crops to the edge."),
    "white_tolerance": ("0 убирает только чистый белый. Увеличивай, если остаются светлые поля. Проверь, что бледные линии сохранились.", "Zero removes only pure white. Increase for off-white borders and check that faint lines remain."),
    "tolerance": ("Допустимое отличие от цвета левого верхнего пикселя. Большой допуск может скрыть тонкие линии.", "Allowed difference from the top-left pixel. High values can remove faint lines."),
    "manual_frame": ("X, Y, ширина, высота в пикселях от левого верхнего угла исходного листа. Например, 20, 10, 500, 300. Заменяет автообрезку и отступ.", "X, Y, width, height in pixels from the original top left, e.g. 20, 10, 500, 300. Overrides trim and margin."),
    "variants": ("Можно выбрать несколько вариантов. Каждый строится из одного обрезанного листа независимо от остальных.", "Choose one or more independent variants of the same cropped sheet."),
    "to": ("Можно отметить несколько форматов. Для каждого создаётся своя папка. Раскрой «Другие форматы» для TIFF, WebP, AVIF, HEIC, HEIF и ICO.", "Select multiple outputs for separate format folders. Expand More formats for TIFF, WebP, AVIF, HEIC, HEIF and ICO."),
    "bundle": ("По умолчанию у каждого листа свой PDF. Можно объединить листы по папкам или собрать один общий PDF.", "Each sheet gets its own PDF by default. You can combine sheets by folder or create a single PDF."),
    "roll_mm": ("Укажи доступную ширину печати в миллиметрах, например 1050. Программа пересчитает DPI без изменения пикселей.", "Enter the printable width in millimetres, e.g. 1050. DPI changes without resampling."),
    "side": ("Какую сторону листа подогнать под ширину рулона. Пропорции сохраняются.", "Choose the side to fit to the roll width. Aspect ratio is preserved."),
    "columns": ("Число частей слева направо. Для двух вертикальных полос поставь 2 столбца и 1 строку.", "Pieces across. For two vertical strips use 2 columns and 1 row."),
    "rows": ("Число частей сверху вниз. Для двух горизонтальных полос поставь 1 столбец и 2 строки.", "Pieces down. For two horizontal strips use 1 column and 2 rows."),
    "rect_unit": ("Начало координат — левый верхний угол после обрезки. Сантиметры рассчитываются по DPI исходного листа.", "Start at the cropped top left. Centimetres use the original render DPI."),
    "rectangles_cm": ("По одной вырезке на строку. X, Y, ширина, высота в см от левого верхнего угла после обрезки. Пример с десятичной запятой — 2,5; 1; 21; 29,7.", "One region per line. X, Y, width, height in cm from the cropped top left. Example 2.5; 1; 21; 29.7."),
    "rectangles": ("По одной вырезке на строку. X, Y, ширина, высота в пикселях от левого верхнего угла после обрезки. Пример — 100, 200, 800, 600.", "One region per line. X, Y, width, height in pixels from the cropped top left, e.g. 100, 200, 800, 600."),
    "png_level": ("Сжатие без потерь от 0 до 9. Чем выше уровень, тем дольше запись и обычно меньше файл. Качество одинаковое.", "Lossless compression from 0 to 9. Higher levels take longer and often reduce file size. Quality stays the same."),
    "timeout": ("Сколько секунд ждать без новых сообщений MapInfo. Увеличь для тяжёлых листов или медленной сети.", "Maximum seconds without new MapInfo messages. Increase for complex layouts or slow networks."),
    "period": ("Шаг повторения штриховки в пикселях для совмещения фрагментов. Оставь 0 для автоподбора. Меняй только при известном периоде.", "Hatch repeat in pixels for tile alignment. Leave at 0 for automatic selection unless the period is known."),
}

OPTIONS = {
    "kind_input": {
        "wor": ("MapInfo откроет рабочие наборы и выведет отчёты в PNG. Остальные форматы создаются после завершения всей очереди.", "MapInfo renders layouts to PNG. Other formats follow after every PNG is ready."),
        "png": ("Обработать уже собранные PNG без запуска MapInfo. Можно обрезать, разрезать и создать PDF или JPG.", "Crop, split or convert existing PNGs without starting MapInfo."),
    },
    "source_mode": {
        "header": ("Взять файл или папку из поля «Источник» наверху окна.", "Read the file or folder in the source bar."),
        "files": ("Скопируй пути выбранных файлов в Проводнике и вставь через Ctrl+V. Остальные файлы папки не попадут в очередь.", "Paste selected file paths from Explorer with Ctrl+V. Other files are excluded."),
        "folders": ("Вставь одну или несколько папок, каждую с новой строки. При необходимости включи вложенные папки.", "Paste one folder per line. Enable subfolders if needed."),
    },
    "action": {
        "plan": ("Проверить состав очереди, DPI, размеры, стили и имена файлов без запуска MapInfo и записи результатов.", "Review queue, DPI, sizes, styles and filenames without starting MapInfo or writing outputs."),
        "proof": ("Собрать листы для просмотра и выбора областей. Для WOR запускается настоящий экспорт. Итоговые файлы в приёмник не записываются.", "Render full sheets for inspection and region selection. WOR inputs require MapInfo. No final files are published."),
        "export": ("Выполнить всю очередь и сохранить выбранные варианты. Если имя занято, к нему добавится номер.", "Run the queue and save selected outputs. Existing files are preserved with a numbered alternative."),
    },
    "pen": {
        "auto": ("Стиль из ближайшего ProjectOptions.ini. Если классификатор не распознан, проверь MinEco 65 перед запуском.", "Read ProjectOptions.ini. Verify the MinEco 65 fallback when no classifier is recognized."),
        "active": ("Оставить библиотеку линий, которая сейчас установлена в профиле MapInfo.", "Keep the line library currently installed in the MapInfo profile."),
    },
    "export_flags": {
        "internal": ("Передать обработку прозрачности штриховок и символов программе MapInfo. Обычно выключено, чтобы использовать устройство вывода.", "Let MapInfo handle hatch and symbol transparency. Off uses the output device."),
        "rop": ("Использовать метод РОП для прозрачного растра. Обычно включено. При проблемах с подложкой сравни пробу с выключенным РОП.", "Use ROP for transparent rasters. Normally on. Compare a proof with ROP off if a background layer looks wrong."),
        "truecolor": ("Выводить растр в полноцветном режиме, когда это возможно. Рекомендуется для цветных подложек и плавных переходов.", "Export raster layers in full colour when possible. Recommended for imagery and gradients."),
    },
    "native_dpi_mode": {
        "adaptive": ("Максимум 300 DPI на отчёт. Если при 100 DPI окно экспорта больше 20 000 пикселей по любой стороне, подбирается наибольшее подходящее целое значение от 99 до 50 DPI. После сбоя по памяти возможен повтор с меньшим DPI в пределах 240 Мп.", "Each layout starts at 300 DPI. If 100 DPI exceeds 20,000 px on either side, use the highest fitting integer from 99 down to 50 DPI. A memory failure allows a lower step within 240 MP."),
        "fixed": ("Один DPI для всей очереди, по умолчанию 150. Если окно экспорта MapInfo превышает 20 000 пикселей по любой стороне, план укажет листы и экспорт не начнётся. Для того же DPI со склейкой выбери расширенный режим.", "Use one DPI for the entire queue, initially 150. If the MapInfo export window exceeds 20,000 px on either side, the plan lists the sheets and export stops before launch. Use extended mode to keep this DPI with tiles."),
    },
    "export_mode": {
        "native": ("Один PNG на отчёт без склейки. Можно задать общий DPI. При адаптивном подборе выбирается первая ступень 300 → 200 → 150 → 125 → 100 DPI, при которой окно помещается в 20 000 × 20 000 px. Если этого недостаточно, подбор продолжается до 50 DPI. После сбоя по памяти или аварии возможен повтор до 240 Мп.", "One image per layout at fixed or adaptive DPI. Adaptive mode tries 300, 200, 150, 125 and 100 DPI within 20,000 px per side. Oversized sheets can go down to 50 DPI. Recovery after a crash or memory error uses up to 240 MP."),
        "extended": ("Сохранить выбранный DPI. В режиме «Авто» большие листы выводятся частями до 19 500 px по стороне. Стыки проверяются перед сборкой.", "Keep render DPI. Auto splits large sheets into tiles up to 19,500 px per side and checks seams before joining."),
    },
    "method": {
        "auto": ("Если лист помещается, вывести целиком. Для большого листа или при сбое прямого вывода использовать фрагменты с тем же DPI.", "Try one image when possible. For large layouts or a failed direct render, use tiles at the same DPI."),
        "direct": ("Только одно изображение с выбранным DPI. Если окно превысит 20 000 px по стороне, выбери «Авто» или штатный режим.", "A single image at the specified DPI. Above 20,000 px per side choose Auto or Standard."),
        "tiles": ("Разделить отчёт на перекрывающиеся участки и собрать один лист. Для отдельных выходных файлов используй «Полосы и сетка».", "Render overlapping tiles and join them into one sheet. For separate output files use Strips and grid."),
    },
    "trim_mode": {
        "white": ("Убрать белые поля до первого содержимого со всех сторон. Для светлых линий уменьши допуск белого.", "Trim white margins to the first content on all sides. Lower white tolerance for faint lines."),
        "corner": ("Взять фон из верхнего левого угла. Подходит для однотонной цветной подложки, если угол свободен.", "Use the top-left pixel as the background. Suitable for solid-colour margins with a clear corner."),
    },
    "variants": {
        "sheet": ("Сохранить весь лист после выбранной обрезки. Можно добавить вырезки и другие варианты.", "Save the entire sheet after trimming. Can be combined with other variants."),
        "roll": ("Подогнать выбранную сторону под ширину печати изменением DPI. Пиксели сохраняются, масштаб печати изменится.", "Fit one side to the printable width by changing DPI. Pixel dimensions stay the same, print scale changes."),
        "rect": ("Сделать отдельные вырезки из обрезанного листа. Задай каждую область одной строкой в сантиметрах или пикселях.", "Cut regions from the trimmed sheet. Enter one rectangle per line in centimetres or pixels."),
        "grid": ("Разделить лист на равные части без перекрытия. Например, 2 столбца и 1 строка дают левую и правую половины.", "Split the sheet without overlap. Two columns and one row give left and right halves."),
    },
    "to": {
        "pdf_screen": ("PDF для просмотра и документации. Встроенный JPEG по умолчанию 83%. Отдельный файл JPG создавать не обязательно.", "Compact PDF with embedded JPEG at 83% by default. No separate JPG is required."),
        "pdf_print": ("PDF с изображением из PNG без потерь. Для печати в масштабе сохрани исходный DPI и проверь размер листа в плане.", "Lossless PDF from PNG. For scale printing retain render DPI and verify sheet size in the plan."),
        "png": ("Сохранить исходный растр без потерь после сборки и обрезки. Для других форматов промежуточный PNG создаётся в любом случае.", "Keep a lossless copy after assembly and trimming. An intermediate PNG is created for other formats regardless."),
        "jpg": ("Отдельное изображение JPEG из готового PNG. Качество настраивается независимо от PDF для экрана.", "JPEG file from the assembled PNG. Set quality independently from the screen PDF."),
        "tiff": ("TIFF без потерь со сжатием Deflate. Для очень больших файлов возможен BigTIFF. Проверь поддержку в программе печати.", "Lossless Deflate TIFF. Large files may require BigTIFF support in the receiving application."),
        "webp": ("Компактное изображение для веба. До 16 383 px по стороне. Сохранение метки DPI не гарантировано.", "Compact web image. Up to 16,383 px per side. DPI metadata may not be preserved."),
        "avif": ("Компактный формат для современных просмотрщиков. До 200 Мп. Метка DPI может не сохраниться.", "Compact format for modern viewers. Up to 200 MP. DPI metadata may not be preserved."),
        "heic": ("Формат семейства HEIF для совместимых устройств. До 200 Мп. Проверь поддержку просмотра у получателя.", "HEIF image for compatible devices. Up to 200 MP. Check viewer support."),
        "heif": ("Контейнер HEIF. До 200 Мп. Поддержка зависит от просмотрщика, метка DPI может не сохраниться.", "HEIF container up to 200 MP. Viewer support varies and the DPI tag may not survive."),
        "ico": ("Значок Windows до 256 px по длинной стороне. Крупное изображение уменьшится.", "Windows icon up to 256 px on the long side. Larger images are reduced."),
    },
    "bundle": {
        "folders": ("Для каждой исходной группы собрать свой многостраничный PDF в порядке очереди.", "One multipage PDF per source group, in queue order."),
        "files": ("Для каждого отчёта сохранить отдельный одностраничный PDF.", "One single-page PDF for each layout."),
        "all": ("Собрать листы всех папок в один PDF по порядку очереди. Сначала проверь номера листов в плане.", "Combine all folders in queue order. Verify page numbers in the plan first."),
    },
    "side": {
        "short": ("Подогнать меньшую сторону под ширину рулона. Длинная сторона пойдёт вдоль рулона.", "Fit the shorter side across the roll. The longer side runs along the roll."),
        "long": ("Подогнать большую сторону под ширину рулона. Итоговый лист будет компактнее.", "Fit the longer side across the roll for a smaller print."),
    },
    "rect_unit": {
        "cm": ("Размеры на исходном листе по его DPI до смены метки. Например, для A4 укажи ширину 21 и высоту 29,7.", "Use the original DPI before retagging. A4 measures 21 by 29.7 cm."),
        "px": ("Точные координаты пикселей на обрезанном изображении. Значения должны быть целыми.", "Use integer pixel coordinates on the trimmed image."),
    },
}

DPI_MODES = {
    "physical": ("Сохранить миллиметры. При смене DPI изменится число пикселей. Увеличение не восстановит мелкие детали.", "Keep paper size. Changing DPI resamples pixels. Enlarging does not restore detail."),
    "pixels": ("Сохранить число пикселей. При смене DPI изменится размер печати. Например, при переходе со 150 на 300 DPI стороны станут вдвое короче.", "Keep pixel count. Print size changes with DPI. Going from 150 to 300 DPI halves both printed sides."),
}


def add_help(field):
    key=field["id"]
    text=FIELDS.get(key)
    options=OPTIONS.get(key,{})
    if key.endswith("_quality"):
        text=("Качество сжатия от 1 до 100. При меньшем значении файл обычно легче, но линии и текст могут потерять чёткость. Размеры в пикселях сохраняются.",
              "Compression quality from 1 to 100. Lower values usually save space but may soften lines and text. Pixel dimensions stay unchanged.")
    elif key in ("jpg_dpi","png_dpi","tiff_dpi","pdf_print_dpi","pdf_screen_dpi"):
        text=("DPI только для этого формата. Оставь пустым, чтобы использовать DPI выбранного варианта листа. Если задашь число, выбери ниже, сохранять пиксели или размер печати.",
              "DPI for this format only. Leave blank to inherit the variant DPI. If set, choose whether to preserve pixels or paper size.")
    elif key.removesuffix("_mode") in ("jpg","png","tiff","pdf_print","pdf_screen") and key.endswith("_mode"):
        options=DPI_MODES
        text=("Выбери, что сохранить при изменении DPI этой копии. Остальные форматы не изменятся.", "Choose what stays fixed when changing this copy's DPI. Other formats are unaffected.")
    if text:
        field["hint_ru"],field["hint"]=text
    for option in field.get("options",[]):
        value=option["value"]
        tip=options.get(value)
        if key=="pen" and not tip:
            tip=(f"Использовать {value} для всей очереди вместо стиля проекта. Закрой MapInfo перед сменой библиотеки.",
                 f"Use {value} for this entire queue instead of the project setting. Close MapInfo before switching libraries.")
        elif key in ("export_dpi","native_dpi"):
            if value=="custom":
                tip=FIELDS["native_custom_dpi" if key=="native_dpi" else "custom_dpi"]
            else:
                tip=(f"Вывести отчёт при {value} DPI. На 10 см листа приходится примерно {round(int(value)*10/2.54)} пикселей. Размер печати сохраняется.",
                     f"Render at {value} DPI, approximately {round(int(value)*10/2.54)} pixels per 10 cm. Print size is preserved.")
        if tip:
            option["tooltip_ru"],option["tooltip"]=tip
