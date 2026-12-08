BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('warehouse', NULL, 'Склад', NULL, 17)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('receipts', 'warehouse', 'Поставки', 'receipts', 10),
    ('suppliers', 'warehouse', 'Поставщики', 'suppliers', 20),
    ('copies', 'warehouse', 'Экземпляры', 'copies', 30)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission
    (role_name, menu_code, can_read, can_create, can_update, can_delete)
SELECT role_name, menu_code, true,
       role_name <> 'readonly_user' AND menu_code IN ('receipts', 'suppliers'),
       role_name <> 'readonly_user' AND menu_code IN ('receipts', 'suppliers'),
       role_name <> 'readonly_user' AND menu_code IN ('receipts', 'suppliers')
FROM (VALUES ('Владелец магазина'), ('Товаровед'), ('readonly_user')) AS roles(role_name)
CROSS JOIN (VALUES ('warehouse'), ('receipts'), ('suppliers'), ('copies')) AS entries(menu_code)
ON CONFLICT DO NOTHING;

ALTER TABLE public."Экземпляр книги" ADD COLUMN IF NOT EXISTS "Поставка_ID" integer;
DO $migration$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_constraint
                   WHERE conrelid = 'public."Поставка"'::regclass
                     AND conname = 'bookshop_receipt_book_unique') THEN
        ALTER TABLE public."Поставка" ADD CONSTRAINT bookshop_receipt_book_unique
            UNIQUE ("Поставка_ID", "Книга_ID");
    END IF;
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_constraint
                   WHERE conrelid = 'public."Экземпляр книги"'::regclass
                     AND conname = 'bookshop_copy_receipt_book_fk') THEN
        ALTER TABLE public."Экземпляр книги" ADD CONSTRAINT bookshop_copy_receipt_book_fk
            FOREIGN KEY ("Поставка_ID", "Книга_ID") REFERENCES public."Поставка" ("Поставка_ID", "Книга_ID");
    END IF;
END
$migration$;
CREATE INDEX IF NOT EXISTS bookshop_copy_receipt_idx
    ON public."Экземпляр книги" ("Поставка_ID") WHERE "Поставка_ID" IS NOT NULL;

CREATE OR REPLACE VIEW bookshop_ui.suppliers AS
SELECT s."Поставщик_ID" AS id, s."Название" AS name, coalesce(s."Аббревиатура", '') AS kind,
       c."Название города" AS city, u."Название улицы" AS street,
       s."Дом" AS building, b."Название" AS bank, s."Номер счета"::text AS account,
       s."Город_ID" AS city_id, s."Улица_ID" AS street_id, s."Банк_ID" AS bank_id
FROM public."Поставщик" AS s
JOIN public."Город" AS c ON c."Город_ID" = s."Город_ID"
JOIN public."Улица" AS u ON u."Улица_ID" = s."Улица_ID"
JOIN public."Банк" AS b ON b."Банк_ID" = s."Банк_ID";

CREATE OR REPLACE VIEW bookshop_ui.receipts AS
SELECT p."Поставка_ID" AS id, p."Номер накладной" AS invoice, p."Дата поставки" AS arrived,
       s."Название" AS supplier, b."Название" AS title, p."Количество" AS quantity,
       p."Цена за экземпляр" AS unit_cost, p."Поставщик_ID" AS supplier_id, p."Книга_ID" AS book_id,
       count(e."Экземпляр_ID")::integer AS linked,
       count(e."Экземпляр_ID") FILTER (WHERE e."Статус экземпляра" = 'На складе')::integer AS available
FROM public."Поставка" AS p
JOIN public."Поставщик" AS s ON s."Поставщик_ID" = p."Поставщик_ID"
JOIN public."Книга" AS b ON b."Книга_ID" = p."Книга_ID"
LEFT JOIN public."Экземпляр книги" AS e ON e."Поставка_ID" = p."Поставка_ID"
GROUP BY p."Поставка_ID", s."Название", b."Название";

CREATE OR REPLACE VIEW bookshop_ui.copies AS
SELECT e."Экземпляр_ID" AS id, b."Название" AS title, e."Статус экземпляра" AS status,
       p."Номер накладной" AS invoice, e."Книга_ID" AS book_id
FROM public."Экземпляр книги" AS e
JOIN public."Книга" AS b ON b."Книга_ID" = e."Книга_ID"
LEFT JOIN public."Поставка" AS p ON p."Поставка_ID" = e."Поставка_ID";

CREATE OR REPLACE FUNCTION bookshop_ui.assert_receipt_permission(action text)
RETURNS void LANGUAGE plpgsql STABLE SET search_path = pg_catalog
AS $function$
BEGIN
    IF NOT EXISTS (
        SELECT FROM bookshop_ui.allowed_menu() AS item
        WHERE item.code = 'receipts'
          AND CASE action
              WHEN 'create' THEN item.can_create
              WHEN 'update' THEN item.can_update
              WHEN 'delete' THEN item.can_delete
              ELSE false END
    ) THEN
        RAISE EXCEPTION USING MESSAGE = 'Операция с поставкой недоступна для вашей роли.', ERRCODE = '42501';
    END IF;
END
$function$;

CREATE OR REPLACE FUNCTION bookshop_ui.receive_supply(
    p_invoice text, p_supplier integer, p_book integer, p_arrived date, p_quantity integer, p_price numeric
)
RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
AS $function$
DECLARE
    receipt_id integer;
BEGIN
    PERFORM bookshop_ui.assert_receipt_permission('create');
    INSERT INTO public."Поставка" (
        "Номер накладной", "Поставщик_ID", "Книга_ID", "Дата поставки", "Количество", "Цена за экземпляр"
    ) VALUES (p_invoice, p_supplier, p_book, p_arrived, p_quantity, p_price)
    RETURNING "Поставка_ID" INTO receipt_id;
    INSERT INTO public."Экземпляр книги" ("Книга_ID", "Поставка_ID")
    SELECT p_book, receipt_id FROM pg_catalog.generate_series(1, p_quantity);
    UPDATE public."Книга" SET "Остаток" = "Остаток" + p_quantity
    WHERE "Книга_ID" = p_book;
    RETURN receipt_id;
END
$function$;

CREATE OR REPLACE FUNCTION bookshop_ui.edit_supply(
    receipt_id integer, p_invoice text, p_supplier integer, p_arrived date, p_price numeric
)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
AS $function$
BEGIN
    PERFORM bookshop_ui.assert_receipt_permission('update');
    UPDATE public."Поставка"
    SET ("Номер накладной", "Поставщик_ID", "Дата поставки", "Цена за экземпляр") =
        (p_invoice, p_supplier, p_arrived, p_price)
    WHERE "Поставка_ID" = receipt_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING MESSAGE = 'Поставка уже удалена.', ERRCODE = '23514';
    END IF;
END
$function$;

CREATE OR REPLACE FUNCTION bookshop_ui.remove_supply(receipt_id integer)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
AS $function$
DECLARE
    receipt_book integer;
    expected integer;
    found_copies integer := 0;
    copy_state text;
BEGIN
    PERFORM bookshop_ui.assert_receipt_permission('delete');
    SELECT "Книга_ID", "Количество" INTO receipt_book, expected
    FROM public."Поставка" WHERE "Поставка_ID" = receipt_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING MESSAGE = 'Поставка уже удалена.', ERRCODE = '23514';
    END IF;
    FOR copy_state IN
        SELECT "Статус экземпляра"
        FROM public."Экземпляр книги" WHERE "Поставка_ID" = receipt_id
        ORDER BY "Экземпляр_ID" FOR UPDATE
    LOOP
        IF copy_state <> 'На складе' THEN
            RAISE EXCEPTION USING MESSAGE = 'В партии есть проданные или зарезервированные экземпляры.', ERRCODE = '23514';
        END IF;
        found_copies := found_copies + 1;
    END LOOP;
    IF found_copies <> expected THEN
        RAISE EXCEPTION USING MESSAGE = 'Поставка без полной привязки к экземплярам не удаляется.', ERRCODE = '23514';
    END IF;
    UPDATE public."Книга" SET "Остаток" = "Остаток" - expected
    WHERE "Книга_ID" = receipt_book AND "Остаток" >= expected;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING MESSAGE = 'Текущий остаток не соответствует количеству в партии.', ERRCODE = '23514';
    END IF;
    DELETE FROM public."Экземпляр книги" WHERE "Поставка_ID" = receipt_id;
    DELETE FROM public."Поставка" WHERE "Поставка_ID" = receipt_id;
END
$function$;

REVOKE ALL ON FUNCTION bookshop_ui.assert_receipt_permission(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION bookshop_ui.receive_supply(text, integer, integer, date, integer, numeric) FROM PUBLIC;
REVOKE ALL ON FUNCTION bookshop_ui.edit_supply(integer, text, integer, date, numeric) FROM PUBLIC;
REVOKE ALL ON FUNCTION bookshop_ui.remove_supply(integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION bookshop_ui.receive_supply(text, integer, integer, date, integer, numeric),
    bookshop_ui.edit_supply(integer, text, integer, date, numeric), bookshop_ui.remove_supply(integer)
    TO "Владелец магазина", "Товаровед";
GRANT SELECT ON bookshop_ui.suppliers, bookshop_ui.receipts, bookshop_ui.copies
    TO "Владелец магазина", "Товаровед", readonly_user;
GRANT SELECT ON public."Город", public."Улица", public."Банк" TO "Товаровед";
GRANT USAGE ON SEQUENCE public."Поставщик_Поставщик_ID_seq" TO "Владелец магазина", "Товаровед";

COMMIT;
