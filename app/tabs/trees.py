"""The trees of the Library and the Notebook: their buttons, symbols, order and menus."""
import vault
from library.tree import HOLDERS, KIND, VALUE, Tree, key
from look import theme
from look.pixels import PixelButton
from markup import symbols
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QMenu, QSizePolicy


class Trees:
    def new_notice(self):
        notice = QLabel(textFormat=Qt.PlainText, wordWrap=True)
        notice.setMinimumWidth(1)  # a long address must not widen the window
        notice.hide()
        return notice

    def new_tree(self, name, fill):
        """name: where the rows opened or closed are kept. fill(menu, file, holder) makes its menu."""
        tree = Tree(self.symbol, theme.symbol, self.settings.value(name, self.settings.value("tree", [], list), list))
        tree.toggled.connect(lambda: self.settings.setValue(name, sorted(tree.changed)))
        tree.customContextMenuRequested.connect(lambda place: self.show_menu(tree, place, fill))
        return tree

    def new_sort_button(self):
        widget = PixelButton()
        widget.setIconSize(QSize(32, 32))
        widget.setCheckable(True)
        widget.setChecked(self.settings.value("descending", False, bool))
        widget.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        widget.toggled.connect(self.sort)
        self.show_sorting(widget)
        return widget

    def new_manage(self, tree, fill):
        widget = PixelButton("Manage")
        menu = QMenu(widget)
        menu.aboutToShow.connect(lambda: fill(menu, self.selected_file(tree), self.selected_folder(tree)))
        widget.setMenu(menu)
        return widget

    def symbol(self, kind, value, label, above):
        chosen = self.remembered("symbols").get(f"{kind}:{value}")
        return chosen if chosen in symbols.SYMBOLS else symbols.usual(kind, value, label, above)

    def set_symbol(self, row, picture):
        """Give a row, as "kind:value", this picture; None for the usual one."""
        kept = self.remembered("symbols")
        kept.pop(row, None)
        self.remember("symbols", kept | ({row: picture} if picture else {}))
        self.tree.redraw()
        self.notes_tree.redraw()

    def categories(self):
        """All categories in the user's order, also one that is not shown just now."""
        usual = [*(f"section:{field}" for field in vault.FIELDS), "section:lessons"]
        chosen = [x for x in self.settings.value("categories", [], list) if x in usual]
        return list(dict.fromkeys(chosen + usual))

    def rearrange(self, name, above):
        """Put this category above another, or at the end."""
        if name == above:
            return
        order = [x for x in self.categories() if x != name]
        order.insert(order.index(above) if above else len(order), name)
        self.settings.setValue("categories", order)
        self.tree.fill(self.pages_listed(), self.tree.chosen())

    def sort(self, descending):
        """One order for both trees."""
        self.settings.setValue("descending", descending)
        for widget in (self.sort_button, self.notes_sort):
            widget.blockSignals(True)
            widget.setChecked(descending)
            widget.blockSignals(False)
            self.show_sorting(widget)
        self.tree.fill(self.pages_listed(), self.tree.chosen())
        self.notes_tree.fill(self.notes_listed(), self.notes_tree.chosen())

    def show_sorting(self, widget):
        down = widget.isChecked()
        widget.setIcon(theme.symbol("sort-za" if down else "sort-az"))
        text = "Sorted Z to A. Click for A to Z." if down else "Sorted A to Z. Click for Z to A."
        widget.setToolTip(text)
        widget.setAccessibleName(text)

    def selected_file(self, tree=None):
        """The page or folder selected in the tree, by default the Notebook's, or "notes"."""
        for item in (tree or self.notes_tree).selectedItems():
            if item.data(0, KIND) in ("folder", "page"):
                return item.data(0, VALUE)
            if item.data(0, KIND) == "lesson":
                return f"lesson:{item.data(0, VALUE)}"
        return "notes"

    def selected_folder(self, tree=None):
        """The folder selected in the tree as "kind:value", or nothing."""
        return next((":".join(key(x)) for x in (tree or self.notes_tree).selectedItems() if x.data(0, KIND) in HOLDERS), None)

    def show_menu(self, tree, place, fill):
        item = tree.itemAt(place)
        file = item.data(0, VALUE) if item and item.data(0, KIND) in ("folder", "page") else "notes"
        if item and item.data(0, KIND) == "lesson":
            file = f"lesson:{item.data(0, VALUE)}"
        menu = QMenu(self)
        fill(menu, file, ":".join(key(item)) if item and item.data(0, KIND) in HOLDERS else None)
        menu.exec(tree.viewport().mapToGlobal(place))
        menu.deleteLater()

    def start_menu(self, menu, holder):
        menu.clear()
        for old in menu.findChildren(QMenu, options=Qt.FindDirectChildrenOnly):
            old.deleteLater()
        if holder:
            self.add_symbols(menu.addMenu("Symbol"), holder)
            menu.addSeparator()

    def add_symbols(self, menu, row):
        chosen = self.remembered("symbols").get(row)

        def add(where, label, picture):
            action = where.addAction(label, lambda: self.set_symbol(row, picture))
            action.setCheckable(True)
            action.setChecked(picture == chosen)
            if picture:
                action.setIcon(theme.symbol(picture))
                action.setIconVisibleInMenu(True)
        add(menu, "Automatic (by name)", None)
        menu.addSeparator()
        symbols.fill(menu, theme.symbol, add)
