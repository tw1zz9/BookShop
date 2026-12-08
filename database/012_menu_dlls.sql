BEGIN;

ALTER TABLE bookshop_ui.menu_route
    ADD COLUMN IF NOT EXISTS dll_name text,
    ADD COLUMN IF NOT EXISTS export_name text;

UPDATE bookshop_ui.menu_route
SET dll_name = coalesce(dll_name, split_part(module_name, '.', 2) || '.dll'),
    export_name = coalesce(export_name, 'BookShop_' || entry_point)
WHERE module_name ~ '^bookshop\.[a-z][a-z0-9_]*$'
  AND entry_point ~ '^[A-Za-z_][A-Za-z_0-9]*$'
  AND (dll_name IS NULL OR export_name IS NULL);

CREATE OR REPLACE FUNCTION bookshop_ui.allowed_menu_dll_routes()
RETURNS TABLE (
    code text, parent_code text, label text, handler text, sort_order integer,
    can_create boolean, can_update boolean, can_delete boolean,
    module_name text, entry_point text, dll_name text, export_name text
)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
    SELECT allowed.*, route.dll_name, route.export_name
    FROM bookshop_ui.allowed_menu_routes() AS allowed
    LEFT JOIN bookshop_ui.menu_route AS route ON route.handler = allowed.handler
$function$;

REVOKE ALL ON FUNCTION bookshop_ui.allowed_menu_dll_routes() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION bookshop_ui.allowed_menu_dll_routes() TO
    "Владелец магазина", "Менеджер по продажам", "Товаровед", "Менеджер по кадрам", readonly_user;

COMMIT;
