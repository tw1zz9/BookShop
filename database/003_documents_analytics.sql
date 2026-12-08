BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('documents', NULL, 'Документы', NULL, 25),
    ('analytics', NULL, 'Аналитика', 'analytics', 26)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('order_document', 'documents', 'Состав заказа', 'order_document', 10),
    ('sales_document', 'documents', 'Выполненные заказы', 'sales_document', 20),
    ('stock_document', 'documents', 'Остатки', 'stock_document', 30),
    ('sql_report', 'documents', 'Редактор SELECT', 'sql_report', 40)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission (role_name, menu_code, can_read)
SELECT role_name, menu_code, true
FROM (VALUES ('Владелец магазина'), ('Менеджер по продажам'), ('readonly_user'), ('Товаровед')) AS roles(role_name)
CROSS JOIN (VALUES ('documents'), ('order_document'), ('sales_document'),
                   ('stock_document'), ('sql_report'), ('analytics')) AS entries(menu_code)
WHERE (menu_code <> 'sql_report' OR role_name = 'Владелец магазина')
  AND (role_name <> 'Товаровед' OR menu_code IN ('documents', 'stock_document'))
ON CONFLICT DO NOTHING;

CREATE OR REPLACE VIEW bookshop_ui.report_orders AS
SELECT number, customer, created, due, status, completed, amount
FROM bookshop_ui.orders;

CREATE OR REPLACE VIEW bookshop_ui.report_lines AS
SELECT o.number, line.title, line.price
FROM bookshop_ui.order_lines AS line
JOIN bookshop_ui.orders AS o ON o.id = line.order_id;

GRANT SELECT ON bookshop_ui.report_orders, bookshop_ui.report_lines
    TO "Владелец магазина", "Менеджер по продажам", readonly_user;

COMMIT;
