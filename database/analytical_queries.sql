-- Параметризованные и аналитические SQL-запросы для отчётности приюта

-- 1. Движение подопечных (поступившие и пристроенные) за заданный период
SELECT
    COUNT(*) FILTER (WHERE arrival_date BETWEEN :start_date AND :end_date) AS arrived_count,
    (
        SELECT COUNT(*)
        FROM adoption_requests
        WHERE status = 'Одобрена'
          AND decision_date::date BETWEEN :start_date AND :end_date
    ) AS adopted_count
FROM animals;

-- 2. Рейтинг востребованных пород по количеству заявок за интервал дат
SELECT
    sp.name AS species_name,
    br.name AS breed_name,
    COUNT(req.id) AS requests_count,
    COUNT(req.id) FILTER (WHERE req.status = 'Одобрена') AS approved_count
FROM adoption_requests req
INNER JOIN animals pet ON pet.id = req.animal_id
INNER JOIN breeds br ON br.id = pet.breed_id
INNER JOIN species sp ON sp.id = br.species_id
WHERE req.request_date::date BETWEEN :start_date AND :end_date
GROUP BY sp.name, br.name
ORDER BY requests_count DESC, approved_count DESC;

-- 3. Заполненность вольеров приюта
SELECT
    code AS cage_code,
    location,
    capacity,
    current_occupancy,
    ROUND((current_occupancy::numeric / capacity) * 100, 1) AS occupancy_percent
FROM cages
ORDER BY occupancy_percent DESC, code ASC;

-- 4. Нагрузка на сотрудников и волонтёров
SELECT
    usr.full_name,
    usr.role,
    COUNT(DISTINCT pet.id) AS curated_animals,
    COUNT(DISTINCT sch.id) AS scheduled_shifts
FROM users usr
LEFT JOIN animals pet ON pet.curator_id = usr.id
LEFT JOIN schedules sch ON sch.user_id = usr.id
WHERE usr.role IN ('staff', 'volunteer')
GROUP BY usr.id, usr.full_name, usr.role
ORDER BY curated_animals DESC, scheduled_shifts DESC;

-- 5. Доступные для пристройства животные с данными о последней вакцинации
WITH recent_vaccinations AS (
    SELECT DISTINCT ON (animal_id)
        animal_id,
        vaccine_name,
        vaccination_date,
        next_due_date
    FROM vaccinations
    ORDER BY animal_id, vaccination_date DESC
)
SELECT
    pet.id,
    pet.name AS animal_name,
    sp.name AS species_name,
    br.name AS breed_name,
    pet.age_months,
    pet.gender,
    pet.color,
    cg.code AS cage_code,
    rv.vaccine_name,
    rv.vaccination_date
FROM animals pet
INNER JOIN species sp ON sp.id = pet.species_id
INNER JOIN breeds br ON br.id = pet.breed_id
INNER JOIN animal_statuses st ON st.id = pet.status_id
LEFT JOIN cages cg ON cg.id = pet.cage_id
LEFT JOIN recent_vaccinations rv ON rv.animal_id = pet.id
WHERE st.name = 'Готов к пристройству'
ORDER BY pet.arrival_date ASC;
