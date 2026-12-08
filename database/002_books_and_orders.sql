BEGIN;

INSERT INTO bookshop_ui.menu VALUES ('orders', NULL, 'Заказы', 'orders', 15)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission VALUES
    ('Владелец магазина', 'orders', true, true, true, true),
    ('Менеджер по продажам', 'orders', true, true, true, true),
    ('readonly_user', 'orders', true, false, false, false)
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS bookshop_ui.applied_migration (
    version integer PRIMARY KEY
);
DO $migration$
BEGIN
    IF NOT EXISTS (SELECT FROM bookshop_ui.applied_migration WHERE version = 2) THEN
        UPDATE bookshop_ui.role_permission
        SET can_create = true, can_update = true, can_delete = role_name = 'Владелец магазина'
        WHERE menu_code = 'catalog' AND role_name IN ('Владелец магазина', 'Товаровед');
        INSERT INTO bookshop_ui.applied_migration VALUES (2);
    END IF;
END
$migration$;

GRANT SELECT ON public."Издательство", public."Город" TO "Товаровед";
GRANT USAGE ON SEQUENCE public."Книга_Книга_ID_seq" TO "Владелец магазина", "Товаровед";
GRANT USAGE ON SEQUENCE public."Заказ_Заказ_ID_seq" TO "Владелец магазина", "Менеджер по продажам";

ALTER TABLE public."Заказ - Экземпляр"
    ADD COLUMN IF NOT EXISTS "Цена позиции" numeric(12,2) CHECK ("Цена позиции" >= 0);

UPDATE public."Заказ - Экземпляр" AS li
SET "Цена позиции" = b."Цена продажная"
FROM public."Экземпляр книги" AS e
JOIN public."Книга" AS b ON b."Книга_ID" = e."Книга_ID"
WHERE e."Экземпляр_ID" = li."Экземпляр_ID" AND li."Цена позиции" IS NULL;

ALTER TABLE public."Заказ - Экземпляр" ALTER COLUMN "Цена позиции" SET NOT NULL;

CREATE OR REPLACE FUNCTION public."стоимость_заказа"("идентификатор_заказа" integer)
RETURNS numeric LANGUAGE sql STABLE SET search_path = pg_catalog
AS $function$
    SELECT coalesce(sum(li."Цена позиции"), 0)
    FROM public."Заказ - Экземпляр" AS li
    WHERE li."Заказ_ID" = идентификатор_заказа
$function$;

-- The parent order lock serializes editing, cancellation and completion.
CREATE OR REPLACE FUNCTION public."обновить_остаток"()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
AS $function$
DECLARE
    order_id integer;
    current_status text;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        RAISE EXCEPTION USING MESSAGE = 'Для замены экземпляра удалите позицию и добавьте новую.', ERRCODE = '23514';
    END IF;
    order_id := CASE WHEN TG_OP = 'INSERT' THEN NEW."Заказ_ID" ELSE OLD."Заказ_ID" END;
    SELECT "Статус" INTO current_status
    FROM public."Заказ" WHERE "Заказ_ID" = order_id FOR UPDATE;
    IF current_status IS NULL OR current_status IN ('Выполнен', 'Отменен') THEN
        RAISE EXCEPTION USING MESSAGE = 'Состав закрытого заказа изменить нельзя.', ERRCODE = '23514';
    END IF;

    IF TG_OP = 'INSERT' THEN
        UPDATE public."Экземпляр книги" AS e
        SET "Статус экземпляра" = 'Зарезервирован'
        FROM public."Книга" AS b
        WHERE e."Экземпляр_ID" = NEW."Экземпляр_ID"
          AND e."Статус экземпляра" = 'На складе' AND b."Книга_ID" = e."Книга_ID"
        RETURNING b."Цена продажная" INTO NEW."Цена позиции";
        IF NOT FOUND THEN
            RAISE EXCEPTION USING MESSAGE = 'Экземпляр уже недоступен для резерва.', ERRCODE = '23514';
        END IF;
        UPDATE public."Заказ" SET "Сумма к оплате" = "Сумма к оплате" + NEW."Цена позиции"
        WHERE "Заказ_ID" = order_id;
        RETURN NEW;
    END IF;

    UPDATE public."Экземпляр книги"
    SET "Статус экземпляра" = 'На складе'
    WHERE "Экземпляр_ID" = OLD."Экземпляр_ID" AND "Статус экземпляра" = 'Зарезервирован';
    IF NOT FOUND THEN
        RAISE EXCEPTION USING MESSAGE = 'Позиция не числится в резерве.', ERRCODE = '23514';
    END IF;
    UPDATE public."Заказ" SET "Сумма к оплате" = "Сумма к оплате" - OLD."Цена позиции"
    WHERE "Заказ_ID" = order_id;
    RETURN OLD;
END
$function$;

DROP TRIGGER IF EXISTS "триггер_остатка" ON public."Заказ - Экземпляр";
CREATE TRIGGER "триггер_остатка" BEFORE INSERT OR UPDATE OR DELETE ON public."Заказ - Экземпляр"
FOR EACH ROW EXECUTE FUNCTION public."обновить_остаток"();

CREATE OR REPLACE FUNCTION bookshop_ui.order_status()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
AS $function$
DECLARE
    line record;
    line_count integer := 0;
BEGIN
    IF NEW."Статус" = OLD."Статус" THEN
        RETURN NEW;
    END IF;
    IF OLD."Статус" IN ('Выполнен', 'Отменен') THEN
        RAISE EXCEPTION USING MESSAGE = 'Закрытый заказ нельзя перевести в другой статус.', ERRCODE = '23514';
    END IF;
    IF NEW."Статус" = 'Отменен' AND EXISTS (
        SELECT FROM public."Заказ - Экземпляр" WHERE "Заказ_ID" = OLD."Заказ_ID"
    ) THEN
        RAISE EXCEPTION USING MESSAGE = 'Перед отменой необходимо снять резерв.', ERRCODE = '23514';
    END IF;
    IF NEW."Статус" = 'Выполнен' THEN
        FOR line IN
            SELECT e."Книга_ID" AS book_id, e."Экземпляр_ID" AS copy_id
            FROM public."Заказ - Экземпляр" AS li
            JOIN public."Экземпляр книги" AS e ON e."Экземпляр_ID" = li."Экземпляр_ID"
            WHERE li."Заказ_ID" = OLD."Заказ_ID"
            ORDER BY e."Книга_ID", e."Экземпляр_ID"
        LOOP
            UPDATE public."Экземпляр книги" SET "Статус экземпляра" = 'Продан'
            WHERE "Экземпляр_ID" = line.copy_id AND "Статус экземпляра" = 'Зарезервирован';
            IF NOT FOUND THEN
                RAISE EXCEPTION USING MESSAGE = 'Не все позиции находятся в резерве.', ERRCODE = '23514';
            END IF;
            UPDATE public."Книга" SET "Остаток" = "Остаток" - 1
            WHERE "Книга_ID" = line.book_id AND "Остаток" > 0;
            IF NOT FOUND THEN
                RAISE EXCEPTION USING MESSAGE = 'Проверьте остаток одного из наименований.', ERRCODE = '23514';
            END IF;
            line_count := line_count + 1;
        END LOOP;
        IF line_count = 0 THEN
            RAISE EXCEPTION USING MESSAGE = 'Добавьте хотя бы одну позицию перед выполнением.', ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END
$function$;

DROP TRIGGER IF EXISTS bookshop_order_status ON public."Заказ";
CREATE TRIGGER bookshop_order_status BEFORE UPDATE OF "Статус" ON public."Заказ"
FOR EACH ROW EXECUTE FUNCTION bookshop_ui.order_status();

CREATE OR REPLACE VIEW bookshop_ui.customers AS
SELECT c."Заказчик_ID" AS id,
       coalesce(l."Название", nullif(concat_ws(' ', p."Фамилия", p."Имя", p."Отчество"), ''),
                'Заказчик №' || c."Заказчик_ID") AS label
FROM public."Заказчик" AS c
LEFT JOIN public."Физическое лицо" AS p ON p."Заказчик_ID" = c."Заказчик_ID"
LEFT JOIN public."Юридическое лицо" AS l ON l."Заказчик_ID" = c."Заказчик_ID";

CREATE OR REPLACE VIEW bookshop_ui.staff_labels AS
SELECT "Сотрудник_ID" AS id, concat_ws(' ', "Фамилия", "Имя", "Отчество") AS label
FROM public."Сотрудник";

CREATE OR REPLACE VIEW bookshop_ui.orders AS
SELECT o."Заказ_ID" AS id, o."Номер заказа" AS number, c.label AS customer,
       o."Дата заказа" AS created, o."Плановая дата выполнения" AS due,
       o."Статус" AS status, o."Сумма к оплате" AS amount,
       o."Заказчик_ID" AS customer_id, o."Сотрудник_ID" AS employee_id,
       o."Фактическая дата выполнения" AS completed
FROM public."Заказ" AS o
JOIN bookshop_ui.customers AS c ON c.id = o."Заказчик_ID";

CREATE OR REPLACE VIEW bookshop_ui.order_lines AS
SELECT li."Заказ - Экземпляр_ID" AS id, li."Заказ_ID" AS order_id,
       e."Экземпляр_ID" AS copy_id, b."Название" AS title, li."Цена позиции" AS price
FROM public."Заказ - Экземпляр" AS li
JOIN public."Экземпляр книги" AS e ON e."Экземпляр_ID" = li."Экземпляр_ID"
JOIN public."Книга" AS b ON b."Книга_ID" = e."Книга_ID";

CREATE OR REPLACE FUNCTION bookshop_ui.change_order(order_id integer, action text, target_id integer)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
AS $function$
DECLARE
    current_status text;
    valid_copy integer;
BEGIN
    IF NOT EXISTS (
        SELECT FROM bookshop_ui.allowed_menu() AS m
        WHERE m.code = 'orders' AND CASE WHEN action = 'delete' THEN m.can_delete ELSE m.can_update END
    ) THEN
        RAISE EXCEPTION USING MESSAGE = 'Операция с заказом недоступна для вашей роли.', ERRCODE = '42501';
    END IF;
    SELECT "Статус" INTO current_status FROM public."Заказ"
    WHERE "Заказ_ID" = order_id FOR UPDATE;
    IF current_status IS NULL OR current_status IN ('Выполнен', 'Отменен') THEN
        RAISE EXCEPTION USING MESSAGE = 'Заказ закрыт или уже удалён.', ERRCODE = '23514';
    END IF;

    CASE action
        WHEN 'reserve' THEN
            SELECT "Экземпляр_ID" INTO valid_copy
            FROM public."Экземпляр книги"
            WHERE "Книга_ID" = target_id AND "Статус экземпляра" = 'На складе'
            ORDER BY "Экземпляр_ID" LIMIT 1 FOR UPDATE SKIP LOCKED;
            IF NOT FOUND THEN
                RAISE EXCEPTION USING MESSAGE = 'Нет экземпляров, доступных для резерва.', ERRCODE = '23514';
            END IF;
            INSERT INTO public."Заказ - Экземпляр" ("Заказ_ID", "Экземпляр_ID")
            VALUES (order_id, valid_copy);
            IF current_status = 'Новый' THEN
                UPDATE public."Заказ" SET "Статус" = 'В обработке' WHERE "Заказ_ID" = order_id;
            END IF;
        WHEN 'release' THEN
            DELETE FROM public."Заказ - Экземпляр"
            WHERE "Заказ_ID" = order_id AND "Заказ - Экземпляр_ID" = target_id;
            IF NOT FOUND THEN
                RAISE EXCEPTION USING MESSAGE = 'Позиция уже удалена.', ERRCODE = '23514';
            END IF;
        WHEN 'ready' THEN
            IF NOT EXISTS (SELECT FROM public."Заказ - Экземпляр" WHERE "Заказ_ID" = order_id) THEN
                RAISE EXCEPTION USING MESSAGE = 'Добавьте позиции заказа.', ERRCODE = '23514';
            END IF;
            UPDATE public."Заказ" SET "Статус" = 'Готов' WHERE "Заказ_ID" = order_id;
        WHEN 'complete' THEN
            UPDATE public."Заказ"
            SET "Статус" = 'Выполнен', "Фактическая дата выполнения" = CURRENT_DATE
            WHERE "Заказ_ID" = order_id;
        WHEN 'cancel' THEN
            DELETE FROM public."Заказ - Экземпляр" WHERE "Заказ_ID" = order_id;
            UPDATE public."Заказ" SET "Статус" = 'Отменен' WHERE "Заказ_ID" = order_id;
        WHEN 'delete' THEN
            IF current_status <> 'Новый' OR EXISTS (
                SELECT FROM public."Заказ - Экземпляр" WHERE "Заказ_ID" = order_id
            ) THEN
                RAISE EXCEPTION USING MESSAGE = 'Удалить можно только новый пустой заказ.', ERRCODE = '23514';
            END IF;
            DELETE FROM public."Заказ" WHERE "Заказ_ID" = order_id;
        ELSE
            RAISE EXCEPTION USING MESSAGE = 'Неизвестная операция с заказом.', ERRCODE = '23514';
    END CASE;
END
$function$;

REVOKE ALL ON FUNCTION bookshop_ui.change_order(integer, text, integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION bookshop_ui.change_order(integer, text, integer)
    TO "Владелец магазина", "Менеджер по продажам";
GRANT SELECT ON bookshop_ui.customers, bookshop_ui.staff_labels, bookshop_ui.orders, bookshop_ui.order_lines
    TO "Владелец магазина", "Менеджер по продажам", readonly_user;

COMMIT;
