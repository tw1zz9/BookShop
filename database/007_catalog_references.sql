BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('authors', 'references', 'Авторы', 'authors', 20),
    ('publishers', 'references', 'Издательства', 'publishers', 30),
    ('cities', 'references', 'Города', 'cities', 40),
    ('streets', 'references', 'Улицы', 'streets', 50),
    ('banks', 'references', 'Банки', 'banks', 60)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission
    (role_name, menu_code, can_read, can_create, can_update, can_delete)
SELECT role_name, menu_code, true,
       role_name = 'Владелец магазина', role_name = 'Владелец магазина', role_name = 'Владелец магазина'
FROM (VALUES ('Владелец магазина'), ('Товаровед'), ('Менеджер по продажам'), ('readonly_user')) AS roles(role_name)
CROSS JOIN (VALUES ('authors'), ('publishers'), ('cities'), ('streets'), ('banks')) AS entries(menu_code)
ON CONFLICT DO NOTHING;

INSERT INTO bookshop_ui.role_permission (role_name, menu_code, can_read) VALUES
    ('Менеджер по кадрам', 'references', true),
    ('Менеджер по кадрам', 'streets', true)
ON CONFLICT DO NOTHING;

GRANT SELECT ON public."Автор", public."Издательство" TO "Менеджер по продажам", "Товаровед";
GRANT SELECT, INSERT, DELETE ON public."Автор - Книга" TO "Товаровед";
GRANT USAGE ON SEQUENCE public."Автор - Книга_Автор - Книга_ID_seq" TO "Владелец магазина", "Товаровед";
GRANT USAGE ON SEQUENCE public."Автор_Автор_ID_seq", public."Издательство_Издательство_ID_seq",
    public."Город_Город_ID_seq", public."Улица_Улица_ID_seq", public."Банк_Банк_ID_seq"
    TO "Владелец магазина";

CREATE INDEX IF NOT EXISTS bookshop_authors_by_book_idx ON public."Автор - Книга" ("Книга_ID");

CREATE OR REPLACE VIEW bookshop_ui.catalog AS
SELECT b."Книга_ID" AS id, b."Название" AS title, b."Год издания" AS year,
       g."Наименование" AS genre, i."Название издательства" AS publisher,
       coalesce(a.authors, '—') AS authors, b."Цена продажная" AS price,
       coalesce(s.available, 0) AS available, coalesce(s.reserved, 0) AS reserved
FROM public."Книга" AS b
JOIN public."Жанр" AS g ON g."Жанр_ID" = b."Жанр_ID"
JOIN public."Издательство" AS i ON i."Издательство_ID" = b."Издательство_ID"
LEFT JOIN LATERAL (
    SELECT string_agg(concat_ws(' ', au."Фамилия", au."Имя", nullif(au."Отчество", '')), ', '
                      ORDER BY au."Фамилия", au."Имя", au."Отчество", au."Автор_ID") AS authors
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

COMMIT;
