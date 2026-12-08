BEGIN;

CREATE SCHEMA IF NOT EXISTS bookshop_ui;

CREATE TABLE IF NOT EXISTS bookshop_ui.menu (
    code text PRIMARY KEY,
    parent_code text REFERENCES bookshop_ui.menu,
    label text NOT NULL CHECK (btrim(label) <> ''),
    handler text,
    sort_order integer NOT NULL CHECK (sort_order >= 0)
);

CREATE TABLE IF NOT EXISTS bookshop_ui.role_permission (
    role_name name NOT NULL,
    menu_code text NOT NULL REFERENCES bookshop_ui.menu ON DELETE CASCADE,
    can_read boolean NOT NULL DEFAULT false,
    can_create boolean NOT NULL DEFAULT false,
    can_update boolean NOT NULL DEFAULT false,
    can_delete boolean NOT NULL DEFAULT false,
    PRIMARY KEY (role_name, menu_code)
);

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('catalog', NULL, 'Каталог', 'catalog', 10),
    ('references', NULL, 'Справочники', NULL, 20),
    ('help', NULL, 'Справка', NULL, 30)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('genres', 'references', 'Жанры', 'genres', 10),
    ('about', 'help', 'О программе', 'about', 10)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission
    (role_name, menu_code, can_read, can_create, can_update, can_delete)
SELECT roles.role_name, menu.code, true,
       roles.role_name = 'Владелец магазина' AND menu.code = 'genres',
       roles.role_name = 'Владелец магазина' AND menu.code = 'genres',
       roles.role_name = 'Владелец магазина' AND menu.code = 'genres'
FROM (VALUES ('Владелец магазина'), ('Менеджер по продажам'),
             ('Товаровед'), ('Менеджер по кадрам'), ('readonly_user')) AS roles(role_name)
CROSS JOIN bookshop_ui.menu AS menu
WHERE menu.code IN ('help', 'about')
   OR (menu.code IN ('catalog', 'references', 'genres') AND roles.role_name <> 'Менеджер по кадрам')
ON CONFLICT (role_name, menu_code) DO NOTHING;

-- session_user identifies the authenticated database login even in a definer function.
CREATE OR REPLACE FUNCTION bookshop_ui.allowed_menu()
RETURNS TABLE (
    code text, parent_code text, label text, handler text, sort_order integer,
    can_create boolean, can_update boolean, can_delete boolean
)
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
    SELECT m.code, m.parent_code, m.label, m.handler, m.sort_order,
           bool_or(p.can_read AND p.can_create),
           bool_or(p.can_read AND p.can_update),
           bool_or(p.can_read AND p.can_delete)
    FROM bookshop_ui.menu AS m
    JOIN bookshop_ui.role_permission AS p ON p.menu_code = m.code
    JOIN pg_catalog.pg_roles AS r ON r.rolname = p.role_name
    JOIN pg_catalog.pg_roles AS login ON login.rolname = session_user
    WHERE NOT login.rolsuper
      AND pg_catalog.pg_has_role(login.oid, r.oid, 'USAGE')
    GROUP BY m.code
    HAVING bool_or(p.can_read)
$function$;

CREATE OR REPLACE VIEW bookshop_ui.catalog AS
SELECT b."Книга_ID" AS id, b."Название" AS title, b."Год издания" AS year,
       g."Наименование" AS genre, i."Название издательства" AS publisher,
       coalesce(a.authors, '—') AS authors, b."Цена продажная" AS price,
       coalesce(s.available, 0) AS available, coalesce(s.reserved, 0) AS reserved
FROM public."Книга" AS b
JOIN public."Жанр" AS g ON g."Жанр_ID" = b."Жанр_ID"
JOIN public."Издательство" AS i ON i."Издательство_ID" = b."Издательство_ID"
LEFT JOIN LATERAL (
    SELECT string_agg(concat_ws(' ', au."Фамилия", au."Имя"), ', '
                      ORDER BY au."Фамилия", au."Имя") AS authors
    FROM public."Автор - Книга" AS ab
    JOIN public."Автор" AS au ON au."Автор_ID" = ab."Автор_ID"
    WHERE ab."Книга_ID" = b."Книга_ID"
) AS a ON true
LEFT JOIN LATERAL (
    SELECT count(*) FILTER (WHERE e."Статус экземпляра" = 'На складе') AS available,
           count(*) FILTER (WHERE e."Статус экземпляра" = 'Зарезервирован') AS reserved
    FROM public."Экземпляр книги" AS e
    WHERE e."Книга_ID" = b."Книга_ID"
) AS s ON true;

REVOKE ALL ON SCHEMA bookshop_ui FROM PUBLIC;
REVOKE ALL ON FUNCTION bookshop_ui.allowed_menu() FROM PUBLIC;
GRANT USAGE ON SCHEMA bookshop_ui TO
    "Владелец магазина", "Менеджер по продажам", "Товаровед", "Менеджер по кадрам", readonly_user;
GRANT EXECUTE ON FUNCTION bookshop_ui.allowed_menu() TO
    "Владелец магазина", "Менеджер по продажам", "Товаровед", "Менеджер по кадрам", readonly_user;
GRANT SELECT ON bookshop_ui.catalog TO
    "Владелец магазина", "Менеджер по продажам", "Товаровед", readonly_user;
GRANT SELECT ON public."Жанр" TO "Менеджер по продажам", "Товаровед";
GRANT USAGE ON SEQUENCE public."Жанр_Жанр_ID_seq" TO "Владелец магазина";

COMMIT;
