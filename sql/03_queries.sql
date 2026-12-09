-- =====================================================================
-- Аналитические и параметризованные SQL-запросы АИС «Приют для животных»
-- =====================================================================

-- Запрос 1: Отчёт о количестве поступивших и пристроенных животных за заданный период
-- Параметры: :start_date, :end_date
SELECT
    (SELECT COUNT(*) FROM animals WHERE arrival_date BETWEEN :start_date AND :end_date) AS arrived_count,
    (SELECT COUNT(*) FROM adoption_requests WHERE status = 'Одобрена' AND decision_date::date BETWEEN :start_date AND :end_date) AS adopted_count;

-- Запрос 2: Рейтинг наиболее востребованных пород по количеству поданных заявок за период
SELECT
    s.name AS species_name,
    b.name AS breed_name,
    COUNT(ar.id) AS requests_count,
    COUNT(ar.id) FILTER (WHERE ar.status = 'Одобрена') AS approved_count
FROM adoption_requests ar
JOIN animals a ON ar.animal_id = a.id
JOIN breeds b ON a.breed_id = b.id
JOIN species s ON b.species_id = s.id
WHERE ar.request_date::date BETWEEN :start_date AND :end_date
GROUP BY s.name, b.name
ORDER BY requests_count DESC, approved_count DESC;

-- Запрос 3: Загруженность вольеров приюта
SELECT
    c.code AS cage_code,
    c.location,
    c.capacity,
    c.current_occupancy,
    ROUND((c.current_occupancy::numeric / c.capacity) * 100, 1) AS occupancy_percent
FROM cages c
ORDER BY occupancy_percent DESC;

-- Запрос 4: Нагрузка на сотрудников и волонтёров (количество курируемых животных и смен)
SELECT
    u.full_name,
    u.role,
    COUNT(DISTINCT a.id) AS curated_animals,
    COUNT(DISTINCT sc.id) AS scheduled_shifts
FROM users u
LEFT JOIN animals a ON a.curator_id = u.id
LEFT JOIN schedules sc ON sc.user_id = u.id
WHERE u.role IN ('staff', 'volunteer')
GROUP BY u.id, u.full_name, u.role
ORDER BY curated_animals DESC, scheduled_shifts DESC;

-- Запрос 5: Каталог животных, доступных для пристройства, с информацией о последней вакцинации (CTE)
WITH latest_vac AS (
    SELECT DISTINCT ON (animal_id)
        animal_id,
        vaccine_name,
        vaccination_date,
        next_due_date
    FROM vaccinations
    ORDER BY animal_id, vaccination_date DESC
)
SELECT
    a.id,
    a.name AS animal_name,
    s.name AS species_name,
    b.name AS breed_name,
    a.age_months,
    a.gender,
    a.color,
    c.code AS cage_code,
    lv.vaccine_name,
    lv.vaccination_date
FROM animals a
JOIN species s ON a.species_id = s.id
JOIN breeds b ON a.breed_id = b.id
JOIN animal_statuses st ON a.status_id = st.id
LEFT JOIN cages c ON a.cage_id = c.id
LEFT JOIN latest_vac lv ON lv.animal_id = a.id
WHERE st.name = 'Готов к пристройству'
ORDER BY a.arrival_date ASC;
