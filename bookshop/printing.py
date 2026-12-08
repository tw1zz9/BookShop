"""Print previews for the rows displayed in a reference table."""

from datetime import datetime
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory


from .i18n import current_language, tr
from .commerce import UserError
from .help_ui import open_local_html


def print_html(title, columns, rows):
    title = escape(title)
    heading = "".join(f'<th scope="col">{escape(column)}</th>' for column in columns)
    body = "\n".join(
        "<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    info = tr('{0:%d.%m.%Y %H:%M} · Записей: {1}').format(datetime.now(), len(rows))
    return f"""<!doctype html>
<html lang="{current_language()}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BookShop · {title}</title>
<style>
    :root {{ background: #f6f2ec; color: #222a36; font: 16px/1.45 system-ui, sans-serif; }}
    main {{ max-width: 52rem; margin: auto; padding: 2.25rem 1rem; }}
    header {{ display: flex; align-items: start; gap: 1rem; justify-content: space-between; }}
    h1 {{ font: bold 2.35rem/1.16 Georgia, serif; margin: 0 0 .3em; }}
    .source {{ color: #4b5563; margin: 0 0 1rem; }}
    button {{ font: inherit; color: white; background: #234d77; border: 0; padding: .55em 1em; }}
    table {{ border-collapse: collapse; width: 100%; table-layout: fixed; background: white; }}
    th, td {{ text-align: left; padding: .45em .75em; border: 1px solid #bab4ac; }}
    th {{ background: #ebe5db; }}
    td {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
    @page {{ size: A4; margin: 14mm; }}
    @media print {{
        :root {{ font-size: 11pt; background: white; color: black; }}
        main {{ padding: 0; }}
        button {{ display: none; }}
        thead {{ display: table-header-group; }}
        tr {{ break-inside: avoid; }}
    }}
</style>
</head>
<body>
<main>
<header>
    <div><h1>{title}</h1><p class="source">BookShop · {info}</p></div>
    <button type="button" onclick="window.print()">{tr("Печать / PDF")}</button>
</header>
<table>
<thead><tr>{heading}</tr></thead>
<tbody>
{body}
</tbody>
</table>
</main>
</body>
</html>
"""


class PrintPreviews:
    def __init__(self):
        self.directory = None

    def show(self, title, columns, rows):
        try:
            if self.directory is None:
                self.directory = TemporaryDirectory(prefix="bookshop-print-", ignore_cleanup_errors=True)
            with NamedTemporaryFile(dir=self.directory.name, suffix=".html", mode="w",
                                    encoding="utf-8", delete=False) as preview:
                preview.write(print_html(title, columns, rows))
                path = Path(preview.name)
        except (OSError, UnicodeError):
            raise UserError(tr('Не удалось создать файл предпросмотра печати.')) from None
        if not open_local_html(path):
            raise UserError(tr('Откройте файл предпросмотра в браузере вручную:\n{0}').format(path))

    def clear(self):
        if self.directory is not None:
            self.directory.cleanup()
            self.directory = None
