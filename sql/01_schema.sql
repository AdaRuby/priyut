-- =====================================================================
-- Схема базы данных АИС «Приют для животных» (СУБД PostgreSQL)
-- Переработано и расширено на основе проекта animal-shelter-postgresql-project
-- Нормализовано до 3НФ
-- =====================================================================

-- 1. Справочник видов животных (species)
CREATE TABLE species (
    id SERIAL PRIMARY KEY,
    name VARCHAR(64) NOT NULL UNIQUE
);

-- 2. Справочник пород животных (breeds)
CREATE TABLE breeds (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    species_id INTEGER NOT NULL REFERENCES species(id) ON DELETE RESTRICT,
    UNIQUE (name, species_id)
);

-- 3. Справочник статусов животных (animal_statuses)
CREATE TABLE animal_statuses (
    id SERIAL PRIMARY KEY,
    name VARCHAR(64) NOT NULL UNIQUE,
    description TEXT
);

-- 4. Вольеры / места содержания (cages)
CREATE TABLE cages (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    location VARCHAR(100) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    current_occupancy INTEGER NOT NULL DEFAULT 0 CHECK (current_occupancy >= 0 AND current_occupancy <= capacity)
);

-- 5. Пользователи системы: администраторы, сотрудники, волонтёры, потенциальные владельцы (users)
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL,
    address VARCHAR(255),
    role VARCHAR(20) NOT NULL DEFAULT 'adopter' CHECK (role IN ('admin', 'staff', 'volunteer', 'adopter')),
    password_hash VARCHAR(256) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- 6. Животные приюта (animals)
CREATE TABLE animals (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    species_id INTEGER NOT NULL REFERENCES species(id) ON DELETE RESTRICT,
    breed_id INTEGER NOT NULL REFERENCES breeds(id) ON DELETE RESTRICT,
    age_months INTEGER NOT NULL CHECK (age_months >= 0),
    gender VARCHAR(10) NOT NULL CHECK (gender IN ('Самец', 'Самка')),
    color VARCHAR(64) NOT NULL,
    arrival_date DATE NOT NULL DEFAULT CURRENT_DATE,
    status_id INTEGER NOT NULL REFERENCES animal_statuses(id) ON DELETE RESTRICT,
    cage_id INTEGER REFERENCES cages(id) ON DELETE SET NULL,
    curator_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    description TEXT
);

-- 7. Медицинские карты и процедуры (medical_records)
CREATE TABLE medical_records (
    id SERIAL PRIMARY KEY,
    animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    vet_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    visit_date DATE NOT NULL DEFAULT CURRENT_DATE,
    procedure_type VARCHAR(64) NOT NULL CHECK (procedure_type IN ('Осмотр', 'Вакцинация', 'Стерилизация', 'Обработка от паразитов', 'Лечение')),
    diagnosis VARCHAR(255),
    treatment TEXT NOT NULL,
    next_visit_date DATE
);

-- 8. Вакцинации животных (vaccinations)
CREATE TABLE vaccinations (
    id SERIAL PRIMARY KEY,
    animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    vet_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    vaccine_name VARCHAR(100) NOT NULL,
    vaccination_date DATE NOT NULL DEFAULT CURRENT_DATE,
    next_due_date DATE
);

-- 9. Заявки на пристройство (adoption_requests)
CREATE TABLE adoption_requests (
    id SERIAL PRIMARY KEY,
    animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    adopter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reviewed_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    request_date TIMESTAMP NOT NULL DEFAULT NOW(),
    status VARCHAR(32) NOT NULL DEFAULT 'На рассмотрении' CHECK (status IN ('На рассмотрении', 'Одобрена', 'Отклонена')),
    housing_conditions VARCHAR(255) NOT NULL,
    experience_notes TEXT,
    decision_comment TEXT,
    decision_date TIMESTAMP
);

-- 10. График дежурств сотрудников и волонтёров (schedules)
CREATE TABLE schedules (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    shift_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    task_description VARCHAR(255) NOT NULL,
    CHECK (end_time > start_time)
);

-- Индексы для ускорения выборок
CREATE INDEX idx_animals_status ON animals(status_id);
CREATE INDEX idx_animals_breed ON animals(breed_id);
CREATE INDEX idx_animals_cage ON animals(cage_id);
CREATE INDEX idx_adoption_requests_status ON adoption_requests(status);
CREATE INDEX idx_adoption_requests_animal ON adoption_requests(animal_id);
CREATE INDEX idx_medical_records_animal ON medical_records(animal_id);
