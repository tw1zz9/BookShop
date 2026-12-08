"""Light and dark palettes for Tk widgets and chart previews."""

from dataclasses import dataclass
from tkinter import font, ttk

LOGIN_INK = "#192A44"


@dataclass(frozen=True)
class Palette:
    paper: str
    panel: str
    ink: str
    muted: str
    line: str
    accent: str
    primary: str
    hover: str
    selection: str
    heading: str
    stripe: str
    error: str
    chart_bar: str


LIGHT = Palette("#F4F1EC", "#FFFEFB", "#192A44", "#526077", "#DFDFE4", "#274E79",
                "#274E79", "#1D4169", "#E2EAF4", "#EAE9E7", "#F7F7F8", "#9B3834", "#965D41")
DARK = Palette("#17212D", "#202C3B", "#EAF0F8", "#AAB9CC", "#3D4D60", "#A9CAF1",
               "#315E91", "#3B6CA3", "#334B67", "#283749", "#243244", "#FFA89F", "#D99677")
current = LIGHT
text_scale = 100
PAPER, WHITE, INK, MUTED, LINE, ACCENT, SELECTION = (
    LIGHT.paper, LIGHT.panel, LIGHT.ink, LIGHT.muted, LIGHT.line, LIGHT.accent, LIGHT.selection
)


def install(root, theme="light", scale=100):
    global current, text_scale, PAPER, WHITE, INK, MUTED, LINE, ACCENT, SELECTION
    current = DARK if theme == "dark" else LIGHT
    text_scale = scale
    PAPER, WHITE, INK, MUTED, LINE, ACCENT, SELECTION = (
        current.paper, current.panel, current.ink, current.muted, current.line,
        current.accent, current.selection
    )
    available = set(font.families(root))
    body = next((name for name in ("Segoe UI", "Noto Sans", "DejaVu Sans")
                 if name in available), font.nametofont("TkDefaultFont").actual("family"))
    serif = next((name for name in ("Georgia", "Noto Serif", "DejaVu Serif")
                  if name in available), body)

    def scaled(points):
        return max(1, round(points * scale / 100))

    text = (body, scaled(11))
    small = (body, scaled(10))
    bold = (body, scaled(11), "bold")
    hover = "#EFEBE4" if theme == "light" else "#2D3E51"
    root.configure(background=PAPER)
    for key, setting in {
        "*Menu.font": text,
        "*TCombobox.font": text,
        "*Menu.background": WHITE,
        "*Menu.foreground": INK,
        "*Menu.activeBackground": SELECTION,
        "*Menu.activeForeground": INK,
        "*TCombobox*Listbox.font": text,
        "*TCombobox*Listbox.background": WHITE,
        "*TCombobox*Listbox.foreground": INK,
        "*TCombobox*Listbox.selectBackground": SELECTION,
        "*TCombobox*Listbox.selectForeground": INK,
    }.items():
        root.option_add(key, setting)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=text, background=PAPER, foreground=INK, troughcolor=PAPER,
                    bordercolor=LINE, lightcolor=LINE, darkcolor=LINE, arrowcolor=INK)
    style.configure("Paper.TFrame", background=PAPER)
    style.configure("Panel.TFrame", background=WHITE)
    style.configure("Ink.TFrame", background=LOGIN_INK)
    style.configure("Title.TLabel", font=(serif, scaled(32)), background=PAPER)
    style.configure("PanelTitle.TLabel", font=(serif, scaled(20)), background=WHITE)
    style.configure("DetailTitle.TLabel", font=(serif, scaled(17)), background=WHITE)
    style.configure("InkTitle.TLabel", font=(serif, scaled(30)), background=LOGIN_INK, foreground="#FFFEFB")
    style.configure("InkText.TLabel", font=text, background=LOGIN_INK, foreground="#E3E9F1")
    style.configure("InkBadge.TLabel", font=bold, background=LOGIN_INK, foreground="#E9B899")
    style.configure("Quiet.TLabel", font=small, foreground=MUTED)
    style.configure("Suggestion.TEntry", foreground=MUTED)
    style.configure("Status.TLabel", font=small, foreground=MUTED, padding=(0, 5))
    style.configure("PanelQuiet.TLabel", font=small, foreground=MUTED, background=WHITE)
    style.configure("Panel.TLabel", background=WHITE)
    style.configure("PanelBold.TLabel", background=WHITE, font=bold)
    style.configure("Error.TLabel", font=small, foreground=current.error, background=WHITE)
    style.configure("Brand.TLabel", background=WHITE, foreground=INK, font=(serif, scaled(19)))
    style.configure("TButton", padding=(14, 8), background=WHITE, bordercolor=LINE, focuscolor=ACCENT)
    style.map("TButton", background=[("pressed", SELECTION), ("active", hover)],
              foreground=[("disabled", MUTED), ("!disabled", INK)])
    style.configure("Primary.TButton", background=current.primary, foreground="#FFFFFF",
                    bordercolor=current.primary, lightcolor=current.primary, darkcolor=current.primary)
    style.map("Primary.TButton", background=[("disabled", current.heading), ("active", current.hover)],
              foreground=[("disabled", MUTED), ("!disabled", "#FFFFFF")])
    style.configure("Nav.TButton", background=WHITE, bordercolor=WHITE, padding=(9, 12))
    style.configure("ActiveNav.TButton", background=SELECTION, bordercolor=SELECTION,
                    foreground=ACCENT, padding=(9, 12), font=bold)
    style.map("ActiveNav.TButton", foreground=[("!disabled", ACCENT)], background=[("active", SELECTION)])
    style.configure("Nav.TMenubutton", background=WHITE, bordercolor=WHITE, padding=(9, 12))
    style.map("Nav.TMenubutton", background=[("active", hover), ("pressed", SELECTION)],
              foreground=[("!disabled", INK)])
    style.configure("ActiveNav.TMenubutton", background=SELECTION, bordercolor=SELECTION,
                    foreground=ACCENT, padding=(9, 12), font=bold)
    style.map("ActiveNav.TMenubutton", background=[("active", SELECTION), ("pressed", SELECTION)],
              foreground=[("!disabled", ACCENT)])
    style.configure("Compact.TButton", padding=(7, 6))
    style.configure("TEntry", padding=(10, 8), fieldbackground=WHITE, foreground=INK,
                    insertcolor=INK, bordercolor=LINE)
    style.map("TEntry", bordercolor=[("focus", ACCENT)],
              fieldbackground=[("readonly", current.heading), ("disabled", current.heading)])
    style.configure("TCombobox", fieldbackground=WHITE, foreground=INK, selectforeground=INK,
                    selectbackground=SELECTION, background=current.heading)
    style.map("TCombobox", fieldbackground=[("readonly", WHITE), ("disabled", current.heading)],
              background=[("active", hover), ("pressed", SELECTION)],
              foreground=[("readonly", INK), ("disabled", MUTED)])
    for control in ("TCheckbutton", "TRadiobutton"):
        style.configure(control, indicatorbackground=WHITE, indicatorforeground=ACCENT, focuscolor=ACCENT)
        style.map(control, background=[("active", PAPER)], foreground=[("disabled", MUTED), ("!disabled", INK)])
    style.configure("Treeview", rowheight=scaled(39), borderwidth=0, background=WHITE,
                    fieldbackground=WHITE, foreground=INK, font=text)
    style.configure("Treeview.Heading", font=bold, padding=(8, 10),
                    background=current.heading, foreground=INK, bordercolor=current.heading)
    style.map("Treeview.Heading", background=[("active", hover)], foreground=[("active", INK)])
    style.map("Treeview", background=[("selected", SELECTION)], foreground=[("selected", INK)])
    style.configure("TSeparator", background=LINE)
    style.configure("TNotebook", background=PAPER, bordercolor=LINE, tabmargins=(0, 0, 0, 0))
    style.configure("TNotebook.Tab", background=current.heading, foreground=INK, padding=(12, 6))
    style.map("TNotebook.Tab", background=[("selected", SELECTION), ("active", hover)])
    style.configure("TScrollbar", background=current.heading, troughcolor=PAPER, arrowcolor=INK)
    style.map("TScrollbar", background=[("active", SELECTION), ("pressed", SELECTION)])
    return body, serif
