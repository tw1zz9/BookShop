-- Run on a new PostgreSQL cluster before restoring book_shop.
BEGIN;
DO $roles$
DECLARE
    label text;
BEGIN
    FOREACH label IN ARRAY ARRAY[
        'Владелец магазина', 'Менеджер по продажам', 'Товаровед', 'Менеджер по кадрам'
    ] LOOP
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = label) THEN
            EXECUTE format('CREATE ROLE %I NOLOGIN', label);
        END IF;
    END LOOP;
    FOREACH label IN ARRAY ARRAY[
        'shop_owner', 'sales_manager', 'merchandiser', 'hr_manager', 'readonly_user'
    ] LOOP
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = label) THEN
            EXECUTE format('CREATE ROLE %I LOGIN', label);
        END IF;
    END LOOP;
END
$roles$;
GRANT "Владелец магазина" TO shop_owner;
GRANT "Менеджер по продажам" TO sales_manager;
GRANT "Товаровед" TO merchandiser;
GRANT "Менеджер по кадрам" TO hr_manager;
COMMIT;
