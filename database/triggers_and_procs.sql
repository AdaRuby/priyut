-- Триггеры и хранимые процедуры обеспечения целостности данных (PL/pgSQL)

CREATE OR REPLACE FUNCTION fn_update_cage_occupancy()
RETURNS TRIGGER AS $$
DECLARE
    max_places INTEGER;
    used_places INTEGER;
BEGIN
    IF TG_OP = 'INSERT' AND NEW.cage_id IS NOT NULL THEN
        SELECT capacity, current_occupancy INTO max_places, used_places
        FROM cages WHERE id = NEW.cage_id FOR UPDATE;
        IF used_places >= max_places THEN
            RAISE EXCEPTION 'Вольер % переполнен (максимум мест: %)', NEW.cage_id, max_places;
        END IF;
        UPDATE cages SET current_occupancy = current_occupancy + 1 WHERE id = NEW.cage_id;
        RETURN NEW;
    END IF;

    IF TG_OP = 'UPDATE' AND OLD.cage_id IS DISTINCT FROM NEW.cage_id THEN
        IF OLD.cage_id IS NOT NULL THEN
            UPDATE cages SET current_occupancy = GREATEST(current_occupancy - 1, 0) WHERE id = OLD.cage_id;
        END IF;
        IF NEW.cage_id IS NOT NULL THEN
            SELECT capacity, current_occupancy INTO max_places, used_places
            FROM cages WHERE id = NEW.cage_id FOR UPDATE;
            IF used_places >= max_places THEN
                RAISE EXCEPTION 'Вольер % переполнен (максимум мест: %)', NEW.cage_id, max_places;
            END IF;
            UPDATE cages SET current_occupancy = current_occupancy + 1 WHERE id = NEW.cage_id;
        END IF;
        RETURN NEW;
    END IF;

    IF TG_OP = 'DELETE' AND OLD.cage_id IS NOT NULL THEN
        UPDATE cages SET current_occupancy = GREATEST(current_occupancy - 1, 0) WHERE id = OLD.cage_id;
        RETURN OLD;
    END IF;

    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_animal_cage_occupancy
AFTER INSERT OR UPDATE OR DELETE ON animals
FOR EACH ROW EXECUTE FUNCTION fn_update_cage_occupancy();


CREATE OR REPLACE FUNCTION fn_check_adoption_request()
RETURNS TRIGGER AS $$
DECLARE
    current_pet_status VARCHAR(64);
BEGIN
    SELECT st.name INTO current_pet_status
    FROM animals pet
    JOIN animal_statuses st ON st.id = pet.status_id
    WHERE pet.id = NEW.animal_id;

    IF current_pet_status IS DISTINCT FROM 'Готов к пристройству' THEN
        RAISE EXCEPTION 'Подача заявки невозможна: текущий статус животного — "%"', current_pet_status;
    END IF;

    IF EXISTS (
        SELECT 1 FROM adoption_requests
        WHERE animal_id = NEW.animal_id
          AND adopter_id = NEW.adopter_id
          AND status = 'На рассмотрении'
    ) THEN
        RAISE EXCEPTION 'Заявитель уже имеет активную заявку на выбранного питомца';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_adoption_request
BEFORE INSERT ON adoption_requests
FOR EACH ROW EXECUTE FUNCTION fn_check_adoption_request();


CREATE OR REPLACE FUNCTION fn_on_adoption_decision()
RETURNS TRIGGER AS $$
DECLARE
    adopted_state_id INTEGER;
BEGIN
    IF NEW.status = 'Одобрена' AND OLD.status IS DISTINCT FROM 'Одобрена' THEN
        SELECT id INTO adopted_state_id FROM animal_statuses WHERE name = 'Пристроен';

        UPDATE animals
        SET status_id = adopted_state_id,
            cage_id = NULL
        WHERE id = NEW.animal_id;

        UPDATE adoption_requests
        SET status = 'Отклонена',
            decision_comment = 'Питомец передан другому владельцу',
            decision_date = NOW()
        WHERE animal_id = NEW.animal_id
          AND id <> NEW.id
          AND status = 'На рассмотрении';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_adoption_request_decision
AFTER UPDATE ON adoption_requests
FOR EACH ROW EXECUTE FUNCTION fn_on_adoption_decision();


CREATE OR REPLACE FUNCTION fn_check_vaccination_dates()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.next_due_date IS NOT NULL AND NEW.next_due_date <= NEW.vaccination_date THEN
        RAISE EXCEPTION 'Дата следующей ревакцинации должна быть позже даты текущей прививки';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_vaccination_dates
BEFORE INSERT OR UPDATE ON vaccinations
FOR EACH ROW EXECUTE FUNCTION fn_check_vaccination_dates();


CREATE OR REPLACE PROCEDURE sp_process_adoption_request(
    p_request_id INTEGER,
    p_reviewer_id INTEGER,
    p_new_status VARCHAR,
    p_comment TEXT
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_new_status NOT IN ('Одобрена', 'Отклонена') THEN
        RAISE EXCEPTION 'Некорректное значение статуса: %', p_new_status;
    END IF;

    UPDATE adoption_requests
    SET status = p_new_status,
        reviewed_by_id = p_reviewer_id,
        decision_comment = p_comment,
        decision_date = NOW()
    WHERE id = p_request_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Заявка с идентификатором % отсутствует', p_request_id;
    END IF;
END;
$$;


CREATE OR REPLACE PROCEDURE sp_add_medical_procedure(
    p_animal_id INTEGER,
    p_vet_id INTEGER,
    p_procedure_type VARCHAR,
    p_diagnosis VARCHAR,
    p_treatment TEXT,
    p_next_visit DATE,
    p_mark_ready BOOLEAN DEFAULT FALSE
)
LANGUAGE plpgsql
AS $$
DECLARE
    target_status_id INTEGER;
BEGIN
    INSERT INTO medical_records (
        animal_id, vet_id, visit_date, procedure_type, diagnosis, treatment, next_visit_date
    )
    VALUES (
        p_animal_id, p_vet_id, CURRENT_DATE, p_procedure_type, p_diagnosis, p_treatment, p_next_visit
    );

    IF p_mark_ready THEN
        SELECT id INTO target_status_id FROM animal_statuses WHERE name = 'Готов к пристройству';
        UPDATE animals SET status_id = target_status_id WHERE id = p_animal_id;
    ELSIF p_procedure_type = 'Лечение' THEN
        SELECT id INTO target_status_id FROM animal_statuses WHERE name = 'На лечении';
        UPDATE animals SET status_id = target_status_id WHERE id = p_animal_id;
    END IF;
END;
$$;
