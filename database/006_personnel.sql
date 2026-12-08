BEGIN;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order)
VALUES ('personnel', NULL, 'Кадры', NULL, 18)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('employees', 'personnel', 'Сотрудники', 'employees', 10),
    ('work_records', 'personnel', 'Трудовые записи', 'work_records', 20),
    ('hr_refs', 'personnel', 'Кадровые справочники', NULL, 30)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.menu (code, parent_code, label, handler, sort_order) VALUES
    ('positions', 'hr_refs', 'Должности', 'positions', 10),
    ('professions', 'hr_refs', 'Профессии', 'professions', 20),
    ('specialties', 'hr_refs', 'Специальности', 'specialties', 30),
    ('qualifications', 'hr_refs', 'Квалификации', 'qualifications', 40),
    ('departments', 'hr_refs', 'Подразделения', 'departments', 50)
ON CONFLICT (code) DO NOTHING;

INSERT INTO bookshop_ui.role_permission
    (role_name, menu_code, can_read, can_create, can_update, can_delete)
SELECT role_name, code, true, handler IS NOT NULL, handler IS NOT NULL, handler IS NOT NULL
FROM (VALUES ('Владелец магазина'), ('Менеджер по кадрам')) AS roles(role_name)
CROSS JOIN bookshop_ui.menu
WHERE code IN ('personnel', 'employees', 'work_records', 'hr_refs',
               'positions', 'professions', 'specialties', 'qualifications', 'departments')
ON CONFLICT DO NOTHING;

GRANT SELECT ON public."Улица" TO "Менеджер по кадрам";
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public."Должность", public."Профессия", public."Специальность",
    public."Квалификация", public."Структура подразделения"
    TO "Менеджер по кадрам";
GRANT USAGE ON SEQUENCE
    public."Сотрудник_Сотрудник_ID_seq", public."Запись в трудовой книжк_Запись_ID_seq",
    public."Должность_Должность_ID_seq", public."Профессия_Профессия_ID_seq",
    public."Специальность_Специальность_ID_seq", public."Квалификация_Квалификация_ID_seq",
    public."Структура подра_Структура подра_seq"
    TO "Владелец магазина", "Менеджер по кадрам";

DO $migration$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_constraint
                   WHERE conrelid = 'public."Запись в трудовой книжке"'::regclass
                     AND conname = 'bookshop_hr_event_date') THEN
        ALTER TABLE public."Запись в трудовой книжке" ADD CONSTRAINT bookshop_hr_event_date
        CHECK (CASE "Вид мероприятия"
            WHEN 'Прием' THEN "Дата приема на работу" IS NOT NULL
            WHEN 'Перевод' THEN "Дата перевода" IS NOT NULL
            WHEN 'Увольнение' THEN "Дата увольнения" IS NOT NULL
            ELSE false
        END);
    END IF;
END
$migration$;

CREATE OR REPLACE VIEW bookshop_ui.employees AS
SELECT s."Сотрудник_ID" AS id, concat_ws(' ',s."Фамилия",s."Имя",s."Отчество") AS name,
       s."Пол"::text AS gender, s."Дата рождения" AS born, s."Трудовой стаж" AS tenure,
       concat_ws(', ', u."Название улицы", s."Дом") AS address,
       (SELECT count(*)::integer FROM public."Запись в трудовой книжке" AS r
        WHERE r."Сотрудник_ID" = s."Сотрудник_ID") AS record_count
FROM public."Сотрудник" AS s
JOIN public."Улица" AS u ON u."Улица_ID" = s."Улица_ID";

CREATE OR REPLACE VIEW bookshop_ui.work_records AS
SELECT r."Запись_ID" AS id, e.name AS employee, r."Сотрудник_ID" AS employee_id,
       r."Вид мероприятия" AS event,
       CASE r."Вид мероприятия" WHEN 'Прием' THEN r."Дата приема на работу"
            WHEN 'Перевод' THEN r."Дата перевода" WHEN 'Увольнение' THEN r."Дата увольнения" END AS event_date,
       d."Наименование" AS position, p."Наименование" AS profession, sp."Наименование" AS specialty,
       k."Наименование" AS qualification, t."Наименование" AS department,
       r."Номер документа" AS document, r."Вид документа" AS document_type,
       coalesce(r."Причина прекращения", '') AS reason
FROM public."Запись в трудовой книжке" AS r
JOIN bookshop_ui.employees AS e ON e.id = r."Сотрудник_ID"
JOIN public."Должность" AS d ON d."Должность_ID" = r."Должность_ID"
JOIN public."Профессия" AS p ON p."Профессия_ID" = r."Профессия_ID"
JOIN public."Специальность" AS sp ON sp."Специальность_ID" = r."Специальность_ID"
JOIN public."Квалификация" AS k ON k."Квалификация_ID" = r."Квалификация_ID"
JOIN public."Структура подразделения" AS t ON t."Структура подразделения_ID" = r."Структура подразделения_ID";

GRANT SELECT ON bookshop_ui.employees, bookshop_ui.work_records
    TO "Владелец магазина", "Менеджер по кадрам";

COMMIT;
