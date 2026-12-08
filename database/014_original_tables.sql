BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('original_tables', 'references', 'Таблицы базы данных', 'original_tables', 60),
    ('author_books', 'references', 'Автор - Книга', 'author_books', 61),
    ('order_copies', 'references', 'Заказ - Экземпляр', 'order_copies', 62)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission (role_name, menu_code, can_read) VALUES
    ('Владелец магазина', 'original_tables', true),
    ('Владелец магазина', 'author_books', true),
    ('Товаровед', 'author_books', true),
    ('Владелец магазина', 'order_copies', true),
    ('Менеджер по продажам', 'order_copies', true),
    ('readonly_user', 'order_copies', true)
ON CONFLICT DO NOTHING;

INSERT INTO bookshop_ui.menu_route (handler, module_name, entry_point, dll_name, export_name)
SELECT code, 'bookshop.original_tables_ui', 'OriginalTables',
       'original_tables_ui.dll', 'BookShop_OriginalTables'
FROM (VALUES ('original_tables'), ('author_books'), ('order_copies')) AS routes(code)
ON CONFLICT (handler) DO NOTHING;

COMMIT;
