BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order)
VALUES ('clients', NULL, 'Клиенты', 'clients', 16)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission
    (role_name, menu_code, can_read, can_create, can_update, can_delete)
VALUES
    ('Владелец магазина', 'clients', true, true, true, true),
    ('Менеджер по продажам', 'clients', true, true, true, true),
    ('readonly_user', 'clients', true, false, false, false)
ON CONFLICT DO NOTHING;

CREATE OR REPLACE VIEW bookshop_ui.client_directory AS
SELECT c."Заказчик_ID" AS id, c."Тип заказчика" AS kind, label.label,
       city."Название города" AS city,
       CASE WHEN pg_catalog.pg_has_role(session_user, 'Владелец магазина', 'USAGE')
                  OR pg_catalog.pg_has_role(session_user, 'Менеджер по продажам', 'USAGE')
            THEN coalesce(p."Телефон", l."Телефон", '')
            ELSE ''
       END AS phone,
       (SELECT count(*)::integer FROM public."Заказ" AS o
        WHERE o."Заказчик_ID" = c."Заказчик_ID") AS order_count
FROM public."Заказчик" AS c
JOIN bookshop_ui.customers AS label ON label.id = c."Заказчик_ID"
LEFT JOIN public."Физическое лицо" AS p ON p."Заказчик_ID" = c."Заказчик_ID"
LEFT JOIN public."Юридическое лицо" AS l ON l."Заказчик_ID" = c."Заказчик_ID"
LEFT JOIN public."Город" AS city ON city."Город_ID" = coalesce(p."Город_ID", l."Город_ID");

CREATE OR REPLACE FUNCTION bookshop_ui.verify_client_subtype()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog
AS $function$
DECLARE
    keys integer[];
    client_id integer;
    client_kind text;
    personal boolean;
    corporate boolean;
BEGIN
    IF TG_OP = 'INSERT' THEN
        keys := ARRAY[NEW."Заказчик_ID"];
    ELSIF TG_OP = 'DELETE' THEN
        keys := ARRAY[OLD."Заказчик_ID"];
    ELSE
        keys := ARRAY[OLD."Заказчик_ID", NEW."Заказчик_ID"];
    END IF;
    FOR client_id IN SELECT DISTINCT unnest(keys) AS value ORDER BY value LOOP
        SELECT "Тип заказчика" INTO client_kind
        FROM public."Заказчик" WHERE "Заказчик_ID" = client_id FOR NO KEY UPDATE;
        IF NOT FOUND THEN
            CONTINUE;
        END IF;
        SELECT EXISTS (SELECT FROM public."Физическое лицо" WHERE "Заказчик_ID" = client_id),
               EXISTS (SELECT FROM public."Юридическое лицо" WHERE "Заказчик_ID" = client_id)
        INTO personal, corporate;
        IF NOT ((client_kind = 'Физическое лицо' AND personal AND NOT corporate)
             OR (client_kind = 'Юридическое лицо' AND corporate AND NOT personal)) THEN
            RAISE EXCEPTION USING MESSAGE = 'У клиента должна быть одна карточка, соответствующая его типу.',
                ERRCODE = '23514';
        END IF;
    END LOOP;
    RETURN NULL;
END
$function$;

DO $migration$
BEGIN
    IF EXISTS (
        SELECT FROM public."Заказчик" AS c
        LEFT JOIN public."Физическое лицо" AS p ON p."Заказчик_ID" = c."Заказчик_ID"
        LEFT JOIN public."Юридическое лицо" AS l ON l."Заказчик_ID" = c."Заказчик_ID"
        WHERE (c."Тип заказчика" = 'Физическое лицо'
               AND (p."Заказчик_ID" IS NULL OR l."Заказчик_ID" IS NOT NULL))
           OR (c."Тип заказчика" = 'Юридическое лицо'
               AND (l."Заказчик_ID" IS NULL OR p."Заказчик_ID" IS NOT NULL))
    ) THEN
        RAISE EXCEPTION 'Обнаружены клиенты с отсутствующим или несовместимым подтипом.';
    END IF;
END
$migration$;

DROP TRIGGER IF EXISTS bookshop_client_kind ON public."Заказчик";
CREATE CONSTRAINT TRIGGER bookshop_client_kind
AFTER INSERT OR UPDATE OR DELETE ON public."Заказчик"
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION bookshop_ui.verify_client_subtype();

DROP TRIGGER IF EXISTS bookshop_client_kind ON public."Физическое лицо";
CREATE CONSTRAINT TRIGGER bookshop_client_kind
AFTER INSERT OR UPDATE OR DELETE ON public."Физическое лицо"
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION bookshop_ui.verify_client_subtype();

DROP TRIGGER IF EXISTS bookshop_client_kind ON public."Юридическое лицо";
CREATE CONSTRAINT TRIGGER bookshop_client_kind
AFTER INSERT OR UPDATE OR DELETE ON public."Юридическое лицо"
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION bookshop_ui.verify_client_subtype();

REVOKE ALL ON FUNCTION bookshop_ui.verify_client_subtype() FROM PUBLIC;
GRANT SELECT ON bookshop_ui.client_directory TO "Владелец магазина", "Менеджер по продажам", readonly_user;
GRANT SELECT ON public."Город", public."Улица", public."Банк" TO "Менеджер по продажам";
GRANT USAGE ON SEQUENCE public."Заказчик_Заказчик_ID_seq",
    public."Физическое лицо_Физическое лицо_seq", public."Юридическое лиц_Юридическое лиц_seq"
    TO "Владелец магазина", "Менеджер по продажам";

COMMIT;
