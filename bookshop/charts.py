"""Shared dashboard image rendering for preview and export."""

from functools import lru_cache
import os
from pathlib import Path

from .i18n import tr
from .styles import DARK, LIGHT


@lru_cache(maxsize=16)
def font(size, bold=False):
    from PIL import ImageFont

    windows = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
    kind = "-Bold.ttf" if bold else ".ttf"
    for path in (
        windows / ("segoeuib.ttf" if bold else "segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu") / ("DejaVuSans" + kind),
        Path("/usr/share/fonts/TTF") / ("DejaVuSans" + kind),
        Path("/usr/share/fonts/dejavu-sans-fonts") / ("DejaVuSans" + kind),
        Path("/usr/share/fonts/truetype/noto") / ("NotoSans-Bold.ttf" if bold else "NotoSans-Regular.ttf"),
    ):
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.truetype("DejaVuSans.ttf", size)


def render(data, include_date=True, theme="light"):
    from PIL import Image, ImageDraw

    colors = DARK if theme == "dark" else LIGHT
    PAPER, INK, QUIET, WHITE, RULE, BLUE, RUST = (
        colors.paper, colors.ink, colors.muted, colors.panel, colors.line, colors.accent, colors.chart_bar
    )
    image = Image.new("RGB", (1220, 665), PAPER)
    draw = ImageDraw.Draw(image)

    def text(position, value, size=16, ink=INK, bold=False, anchor="la"):
        draw.text(position, str(value), fill=ink, font=font(size, bold), anchor=anchor)

    def panel(bounds, title, caption):
        x0, y0, x1, y1 = bounds
        draw.rounded_rectangle(bounds, radius=12, fill=WHITE, outline=RULE, width=1)
        text((x0 + 22, y0 + 16), title, 21, bold=True)
        text((x0 + 22, y0 + 44), caption, 15, QUIET)

    def plot(bounds, labels, values, bars=False):
        left, top, right, bottom = bounds
        if not values:
            text(((left + right) // 2, (top + bottom) // 2), tr('За выбранный период заказов нет'),
                 16, QUIET, anchor="mm")
            return
        top_value = max(max(values), 1)
        if bars:
            top_value = max(4, ((int(top_value) + 3) // 4) * 4)
        for tick in range(5):
            y = bottom - (bottom - top) * tick / 4
            draw.line((left, y, right, y), fill=RULE, width=1)
            mark = tr('{0:g} тыс.').format(float(top_value) * tick / 4000) if top_value >= 10000 else f"{float(top_value) * tick / 4:g}"
            text((left - 9, y), mark, 13, QUIET, anchor="rm")
        step = (right - left) / len(values)
        points = [(left + (i + .5) * step, bottom - (bottom - top) * float(value / top_value))
                  for i, value in enumerate(values)]
        if bars:
            for x, y in points:
                h = min(17, step * .27)
                if bottom > y:
                    draw.rectangle((x - h, y, x + h, bottom), fill=RUST)
        else:
            if len(points) > 1:
                draw.line(points, fill=BLUE, width=3, joint="curve")
            for x, y in points:
                draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=BLUE)
        label_every = max(1, (len(labels) * 53 + right - left - 1) // (right - left))
        for idx in range(0, len(labels), label_every):
            text((int(points[idx][0]), bottom + 9), labels[idx], 13, QUIET, anchor="ma")

    period = f"{data.start:%d.%m.%Y} — {data.end:%d.%m.%Y}"
    amount = f"{sum(data.totals):,.2f}".replace(",", " ").replace(".", ",").removesuffix(",00")
    text((18, 13), tr('{0} выполнено').format(data.order_count), 24, bold=True)
    text((330, 13), tr('{0} ₽ к оплате').format(amount), 24, bold=True)
    if include_date:
        text((1200, 20), period, 16, QUIET, anchor="ra")
    panel((12, 62, 1208, 352), tr('Сумма выполненных заказов'), tr('Сумма к оплате по месяцам, ₽'))
    plot((91, 145, 1167, 304), data.months, data.totals)
    panel((12, 367, 595, 653), tr('Выполненные заказы'), tr('Заказы по месяцам, шт.'))
    plot((72, 448, 562, 611), data.months, data.quantities, bars=True)
    panel((609, 367, 1208, 653), tr('Лидеры продаж'), tr('Наименования по числу проданных экземпляров'))
    if not data.titles:
        text((908, 531), tr('За выбранный период продаж нет'), 16, QUIET, anchor="mm")
    else:
        largest = max(count for _, count in data.titles)
        for i, (title, count) in enumerate(data.titles):
            y = 446 + 38 * i
            label = title
            while draw.textlength(label, font=font(15)) > 246:
                label = label[:-2] + "…"
            text((633, y + 4), label, 15)
            draw.rounded_rectangle((887, y, 1150, y + 22), radius=4, fill=colors.heading)
            draw.rounded_rectangle((887, y, 887 + 263 * count / largest, y + 22), radius=4, fill=BLUE)
            text((1182, y + 3), count, 15, anchor="ra")
    return image
