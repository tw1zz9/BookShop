BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order)
VALUES ('activity', 'more', 'Журнал действий', 'activity', 30)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission (role_name, menu_code, can_read)
VALUES ('Владелец магазина', 'activity', true)
ON CONFLICT DO NOTHING;

COMMIT;
