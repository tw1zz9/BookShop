BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order)
VALUES ('guide', 'help', 'Руководство пользователя', 'guide', 5)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission (role_name, menu_code, can_read)
SELECT role_name, 'guide', can_read
FROM bookshop_ui.role_permission
WHERE menu_code = 'about' AND can_read
ON CONFLICT DO NOTHING;

COMMIT;
