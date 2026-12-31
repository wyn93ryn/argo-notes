"""The Settings tab: theme, font, size and style."""
from dataclasses import asdict, replace

from look import looks, theme
from look.pixels import PixelChoice
from PySide6.QtWidgets import QFormLayout, QWidget

from tabs.common import button, column

SAMPLE = """# How a page looks

The quick brown fox **jumps** over the *lazy* dog. 다람쥐 헌 쳇바퀴에 타고파. 0123456789 [a link](https://example.org)

> A quotation, and `some code`.

| Light | Range |
|---|---|
| White | 15 M |
"""


class SettingsTab:
    def settings_tab(self):
        """How Argo looks. A choice shows at once, and is kept."""
        self.choices = {}
        form = QWidget()
        layout = QFormLayout(form)
        usual = looks.system_font()
        for name, label, options in (
                ("theme", "Theme", {x: y[0] for x, y in looks.THEMES.items()}),
                ("shade", "Light or dark", looks.SHADES),
                ("font", "Font", {"": f"System font ({usual})"} | {x: x for x in looks.families()}),
                ("size", "Font size", {x: str(x) for x in looks.SIZES}),
                ("style", "Style", looks.STYLES),
                ("letters", "Letters", looks.LETTERS)):
            widget = self.choices[name] = PixelChoice()
            widget.setAccessibleName(label)
            for value, text in options.items():
                widget.addItem(text, value)
            widget.activated.connect(lambda _, name=name, widget=widget: self.set_look(
                replace(theme.look, **{name: widget.currentData()})))
            layout.addRow(label, widget)
        self.choices["theme"].setToolTip("System colors: Rosé Pine Dawn when light; when dark, grays with the desktop's accent color.")
        self.choices["letters"].setToolTip("Pixel: letters drawn dot by dot, as the pictures are. Smooth: the font chosen above.")
        self.choices["size"].setToolTip("Of notes and pages. Buttons and lists grow half as much. Pixel letters take the nearest size at which they are sharp.")
        layout.addRow(button("Back to the first look", lambda: self.set_look(looks.Look())))
        self.sample = theme.Page()
        self.sample.setOpenLinks(False)
        self.sample.setFont(theme.text_font())
        self.show_markdown(SAMPLE, self.sample)
        self.show_look()
        box = column(form, self.sample)
        box.layout().setStretch(1, 1)
        return box

    def set_look(self, look):
        self.remember("look", asdict(look))
        theme.apply(look)
        self.retheme()

    def show_look(self):
        for name, widget in self.choices.items():
            widget.setCurrentIndex(widget.findData(getattr(theme.look, name)))
        pixel = theme.look.letters == "pixel"
        self.choices["font"].setEnabled(not pixel)
        self.choices["font"].setToolTip("Pixel letters have a font of their own. Choose Smooth under Letters to use this one." if pixel else "")
        for number, name in enumerate(looks.THEMES):
            self.choices["theme"].setItemIcon(number, theme.swatch(name))
