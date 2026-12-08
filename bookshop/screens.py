"""Registered entry points for the menu returned by PostgreSQL."""

from dataclasses import dataclass
from .catalog_refs import REFERENCE_PAGES
from .native_modules import invoke, library_name
from .personnel import PERSONNEL_PAGES
from .reports import REPORT_ACTIONS
from .warehouse import WAREHOUSE_PAGES
from .widgets import Grid, contains, money


@dataclass(frozen=True)
class Screen:
    module_name: str
    entry_point: str
    dependencies: tuple = ()
    takes_selection: bool = False
    root_only: bool = False

    @property
    def dll_name(self):
        return library_name(self.module_name)

    @property
    def export_name(self):
        return f"BookShop_{self.entry_point}"

    def matches(self, item):
        return (item.module_name, item.entry_point, item.dll_name, item.export_name) == (
            self.module_name, self.entry_point, self.dll_name, self.export_name,
        )

    def show(self, app, item, selected_id):
        if self.root_only:
            args = (app.root,)
        else:
            dependencies = (*self.dependencies, selected_id) if self.takes_selection else self.dependencies
            args = (app, item, *dependencies)
        invoke(self.module_name, self.entry_point, args)


SCREENS = {
    "catalog": Screen("bookshop.catalog_ui", "Catalog", takes_selection=True),
    "genres": Screen("bookshop.catalog_ui", "Genres"),
    "orders": Screen("bookshop.orders_ui", "Orders", (Grid, money, contains), takes_selection=True),
    "clients": Screen("bookshop.clients_ui", "Clients", (Grid, contains)),
    "guide": Screen("bookshop.help_ui", "open_guide", root_only=True),
    "about": Screen("bookshop.help_ui", "about_page"),
    "analytics": Screen("bookshop.analytics_ui", "Analytics"),
    "settings": Screen("bookshop.settings_ui", "Settings"),
    "password": Screen("bookshop.settings_ui", "PasswordPage"),
    "activity": Screen("bookshop.activity_ui", "activity_page", (Grid,)),
    **dict.fromkeys(("original_tables", "author_books", "order_copies"),
                    Screen("bookshop.original_tables_ui", "OriginalTables")),
    **dict.fromkeys(REFERENCE_PAGES, Screen("bookshop.catalog_refs_ui", "ReferencePage", (Grid, contains))),
    **dict.fromkeys(PERSONNEL_PAGES, Screen("bookshop.personnel_ui", "Personnel", (Grid, contains),
                                          takes_selection=True)),
    **dict.fromkeys(WAREHOUSE_PAGES, Screen("bookshop.warehouse_ui", "Warehouse", (Grid, money, contains))),
    **dict.fromkeys(REPORT_ACTIONS, Screen("bookshop.documents_ui", "Documents")),
}
