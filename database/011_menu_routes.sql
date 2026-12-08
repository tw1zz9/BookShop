BEGIN;

CREATE TABLE IF NOT EXISTS bookshop_ui.menu_route (
    handler text PRIMARY KEY,
    module_name text NOT NULL CHECK (btrim(module_name) <> ''),
    entry_point text NOT NULL CHECK (btrim(entry_point) <> '')
);

INSERT INTO bookshop_ui.menu_route (handler, module_name, entry_point) VALUES
    ('catalog', 'bookshop.catalog_ui', 'Catalog'),
    ('genres', 'bookshop.catalog_ui', 'Genres'),
    ('orders', 'bookshop.orders_ui', 'Orders'),
    ('clients', 'bookshop.clients_ui', 'Clients'),
    ('receipts', 'bookshop.warehouse_ui', 'Warehouse'),
    ('suppliers', 'bookshop.warehouse_ui', 'Warehouse'),
    ('copies', 'bookshop.warehouse_ui', 'Warehouse'),
    ('employees', 'bookshop.personnel_ui', 'Personnel'),
    ('work_records', 'bookshop.personnel_ui', 'Personnel'),
    ('positions', 'bookshop.personnel_ui', 'Personnel'),
    ('professions', 'bookshop.personnel_ui', 'Personnel'),
    ('specialties', 'bookshop.personnel_ui', 'Personnel'),
    ('qualifications', 'bookshop.personnel_ui', 'Personnel'),
    ('departments', 'bookshop.personnel_ui', 'Personnel'),
    ('authors', 'bookshop.catalog_refs_ui', 'ReferencePage'),
    ('publishers', 'bookshop.catalog_refs_ui', 'ReferencePage'),
    ('cities', 'bookshop.catalog_refs_ui', 'ReferencePage'),
    ('streets', 'bookshop.catalog_refs_ui', 'ReferencePage'),
    ('banks', 'bookshop.catalog_refs_ui', 'ReferencePage'),
    ('order_document', 'bookshop.documents_ui', 'Documents'),
    ('sales_document', 'bookshop.documents_ui', 'Documents'),
    ('stock_document', 'bookshop.documents_ui', 'Documents'),
    ('sql_report', 'bookshop.documents_ui', 'Documents'),
    ('analytics', 'bookshop.analytics_ui', 'Analytics'),
    ('guide', 'bookshop.help_ui', 'open_guide'),
    ('about', 'bookshop.help_ui', 'about_page'),
    ('settings', 'bookshop.settings_ui', 'Settings'),
    ('password', 'bookshop.settings_ui', 'PasswordPage'),
    ('activity', 'bookshop.activity_ui', 'activity_page')
ON CONFLICT (handler) DO NOTHING;

CREATE OR REPLACE FUNCTION bookshop_ui.allowed_menu_routes()
RETURNS TABLE (
    code text, parent_code text, label text, handler text, sort_order integer,
    can_create boolean, can_update boolean, can_delete boolean,
    module_name text, entry_point text
)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
    SELECT allowed.*, route.module_name, route.entry_point
    FROM bookshop_ui.allowed_menu() AS allowed
    LEFT JOIN bookshop_ui.menu_route AS route ON route.handler = allowed.handler
$function$;

REVOKE ALL ON FUNCTION bookshop_ui.allowed_menu_routes() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION bookshop_ui.allowed_menu_routes() TO
    "Владелец магазина", "Менеджер по продажам", "Товаровед", "Менеджер по кадрам", readonly_user;

COMMIT;
