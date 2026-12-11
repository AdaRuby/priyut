-- Структура реляционной БД АИС «Приют для животных» (PostgreSQL, 3НФ)

CREATE TABLE species (
    id SERIAL PRIMARY KEY,
    name VARCHAR(64) NOT NULL UNIQUE
);

CREATE TABLE breeds (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    species_id INTEGER NOT NULL REFERENCES species(id) ON DELETE RESTRICT,
    CONSTRAINT uq_breeds_name_species UNIQUE (name, species_id)
);

CREATE TABLE animal_statuses (
    id SERIAL PRIMARY KEY,
    name VARCHAR(64) NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE cages (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    location VARCHAR(100) NOT NULL,
    capacity INTEGER NOT NULL,
    current_occupancy INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT chk_cages_positive_capacity CHECK (capacity > 0),
    CONSTRAINT chk_cages_occupancy_range CHECK (current_occupancy >= 0 AND current_occupancy <= capacity)
);

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL,
    address VARCHAR(255),
    role VARCHAR(20) NOT NULL DEFAULT 'adopter',
    password_hash VARCHAR(256) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_users_role_valid CHECK (role IN ('admin', 'staff', 'volunteer', 'adopter'))
);

CREATE TABLE animals (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    species_id INTEGER NOT NULL REFERENCES species(id) ON DELETE RESTRICT,
    breed_id INTEGER NOT NULL REFERENCES breeds(id) ON DELETE RESTRICT,
    age_months INTEGER NOT NULL,
    gender VARCHAR(10) NOT NULL,
    color VARCHAR(64) NOT NULL,
    arrival_date DATE NOT NULL DEFAULT CURRENT_DATE,
    status_id INTEGER NOT NULL REFERENCES animal_statuses(id) ON DELETE RESTRICT,
    cage_id INTEGER REFERENCES cages(id) ON DELETE SET NULL,
    curator_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    description TEXT,
    CONSTRAINT chk_animals_age_valid CHECK (age_months >= 0),
    CONSTRAINT chk_animals_gender_valid CHECK (gender IN ('Самец', 'Самка'))
);

CREATE TABLE medical_records (
    id SERIAL PRIMARY KEY,
    animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    vet_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    visit_date DATE NOT NULL DEFAULT CURRENT_DATE,
    procedure_type VARCHAR(64) NOT NULL,
    diagnosis VARCHAR(255),
    treatment TEXT NOT NULL,
    next_visit_date DATE,
    CONSTRAINT chk_med_procedure_type CHECK (
        procedure_type IN ('Осмотр', 'Вакцинация', 'Стерилизация', 'Обработка от паразитов', 'Лечение')
    )
);

CREATE TABLE vaccinations (
    id SERIAL PRIMARY KEY,
    animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    vet_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    vaccine_name VARCHAR(100) NOT NULL,
    vaccination_date DATE NOT NULL DEFAULT CURRENT_DATE,
    next_due_date DATE
);

CREATE TABLE adoption_requests (
    id SERIAL PRIMARY KEY,
    animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    adopter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reviewed_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    request_date TIMESTAMP NOT NULL DEFAULT NOW(),
    status VARCHAR(32) NOT NULL DEFAULT 'На рассмотрении',
    housing_conditions VARCHAR(255) NOT NULL,
    experience_notes TEXT,
    decision_comment TEXT,
    decision_date TIMESTAMP,
    CONSTRAINT chk_adoption_requests_status CHECK (status IN ('На рассмотрении', 'Одобрена', 'Отклонена'))
);

CREATE TABLE schedules (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    shift_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    task_description VARCHAR(255) NOT NULL,
    CONSTRAINT chk_schedules_time_bounds CHECK (end_time > start_time)
);

CREATE INDEX idx_animals_status_id ON animals(status_id);
CREATE INDEX idx_animals_breed_id ON animals(breed_id);
CREATE INDEX idx_animals_cage_id ON animals(cage_id);
CREATE INDEX idx_requests_status ON adoption_requests(status);
CREATE INDEX idx_requests_animal_id ON adoption_requests(animal_id);
CREATE INDEX idx_med_records_animal_id ON medical_records(animal_id);
