BEGIN;

INSERT INTO bookshop_ui.role_permission (role_name, menu_code, can_read)
SELECT role_name, menu_code, true
FROM (VALUES
    ('Владелец магазина'),
    ('Менеджер по продажам'),
    ('Товаровед'),
    ('Менеджер по кадрам'),
    ('readonly_user')
) AS roles(role_name)
CROSS JOIN (VALUES
    ('documents'),
    ('order_document'),
    ('sales_document'),
    ('stock_document'),
    ('analytics')
) AS entries(menu_code)
ON CONFLICT (role_name, menu_code) DO UPDATE SET can_read = EXCLUDED.can_read;

GRANT SELECT ON bookshop_ui.report_orders, bookshop_ui.report_lines
    TO "Товаровед", "Менеджер по кадрам";

GRANT SELECT (title, genre, authors, publisher, available, reserved, price)
    ON bookshop_ui.catalog TO "Менеджер по кадрам";

COMMIT;
