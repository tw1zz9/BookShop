BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order)
VALUES ('more', NULL, 'Разное', NULL, 32)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('settings', 'more', 'Настройки', 'settings', 10),
    ('password', 'more', 'Сменить пароль', 'password', 20)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission (role_name, menu_code, can_read)
SELECT role_name, menu_code, true
FROM (VALUES ('Владелец магазина'), ('Менеджер по продажам'), ('Товаровед'),
             ('Менеджер по кадрам'), ('readonly_user')) AS roles(role_name)
CROSS JOIN (VALUES ('more'), ('settings'), ('password')) AS entries(menu_code)
ON CONFLICT DO NOTHING;

COMMIT;
