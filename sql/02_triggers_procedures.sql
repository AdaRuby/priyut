-- =====================================================================
-- Триггеры и хранимые процедуры АИС «Приют для животных»
-- =====================================================================

-- 1. Триггер контроля вместимости вольера и автоматического пересчёта current_occupancy
CREATE OR REPLACE FUNCTION fn_update_cage_occupancy()
RETURNS TRIGGER AS $$
DECLARE
    v_cap INTEGER;
    v_occ INTEGER;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.cage_id IS NOT NULL THEN
            SELECT capacity, current_occupancy INTO v_cap, v_occ FROM cages WHERE id = NEW.cage_id FOR UPDATE;
            IF v_occ >= v_cap THEN
                RAISE EXCEPTION 'Вольер % заполнен (вместимость: %)', NEW.cage_id, v_cap;
            END IF;
            UPDATE cages SET current_occupancy = current_occupancy + 1 WHERE id = NEW.cage_id;
        END IF;
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        IF OLD.cage_id IS DISTINCT FROM NEW.cage_id THEN
            IF OLD.cage_id IS NOT NULL THEN
                UPDATE cages SET current_occupancy = GREATEST(current_occupancy - 1, 0) WHERE id = OLD.cage_id;
            END IF;
            IF NEW.cage_id IS NOT NULL THEN
                SELECT capacity, current_occupancy INTO v_cap, v_occ FROM cages WHERE id = NEW.cage_id FOR UPDATE;
                IF v_occ >= v_cap THEN
                    RAISE EXCEPTION 'Вольер % заполнен (вместимость: %)', NEW.cage_id, v_cap;
                END IF;
                UPDATE cages SET current_occupancy = current_occupancy + 1 WHERE id = NEW.cage_id;
            END IF;
        END IF;
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        IF OLD.cage_id IS NOT NULL THEN
            UPDATE cages SET current_occupancy = GREATEST(current_occupancy - 1, 0) WHERE id = OLD.cage_id;
        END IF;
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_animal_cage_occupancy
AFTER INSERT OR UPDATE OR DELETE ON animals
FOR EACH ROW EXECUTE FUNCTION fn_update_cage_occupancy();

-- 2. Триггер проверки возможности подачи заявки на пристройство
-- Подать заявку можно только на животное со статусом «Готов к пристройству»
CREATE OR REPLACE FUNCTION fn_check_adoption_request()
RETURNS TRIGGER AS $$
DECLARE
    v_status_name VARCHAR(64);
BEGIN
    SELECT s.name INTO v_status_name
    FROM animals a
    JOIN animal_statuses s ON a.status_id = s.id
    WHERE a.id = NEW.animal_id;

    IF v_status_name IS DISTINCT FROM 'Готов к пристройству' THEN
        RAISE EXCEPTION 'Невозможно оформить заявку: животное имеет статус "%" (ожидается "Готов к пристройству")', v_status_name;
    END IF;

    -- Проверка на дублирование активной заявки от того же пользователя
    IF EXISTS (
        SELECT 1 FROM adoption_requests
        WHERE animal_id = NEW.animal_id
          AND adopter_id = NEW.adopter_id
          AND status = 'На рассмотрении'
    ) THEN
        RAISE EXCEPTION 'У данного пользователя уже есть активная заявка на это животное';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_adoption_request
BEFORE INSERT ON adoption_requests
FOR EACH ROW EXECUTE FUNCTION fn_check_adoption_request();

-- 3. Триггер автоматического обновления статуса животного и освобождения вольера при одобрении заявки
CREATE OR REPLACE FUNCTION fn_on_adoption_decision()
RETURNS TRIGGER AS $$
DECLARE
    v_adopted_status_id INTEGER;
    v_available_status_id INTEGER;
BEGIN
    IF NEW.status = 'Одобрена' AND OLD.status IS DISTINCT FROM 'Одобрена' THEN
        SELECT id INTO v_adopted_status_id FROM animal_statuses WHERE name = 'Пристроен';
        UPDATE animals
        SET status_id = v_adopted_status_id,
            cage_id = NULL
        WHERE id = NEW.animal_id;

        -- Отклоняем остальные ожидающие заявки на это животное
        UPDATE adoption_requests
        SET status = 'Отклонена',
            decision_comment = 'Питомец пристроен другому владельцу',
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

-- 4. Триггер проверки даты следующей вакцинации
CREATE OR REPLACE FUNCTION fn_check_vaccination_dates()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.next_due_date IS NOT NULL AND NEW.next_due_date <= NEW.vaccination_date THEN
        RAISE EXCEPTION 'Дата следующей вакцинации должна быть позже даты текущей прививки';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_vaccination_dates
BEFORE INSERT OR UPDATE ON vaccinations
FOR EACH ROW EXECUTE FUNCTION fn_check_vaccination_dates();

-- 5. Хранимая процедура обработки заявки на пристройство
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
        RAISE EXCEPTION 'Недопустимый статус решения: %', p_new_status;
    END IF;

    UPDATE adoption_requests
    SET status = p_new_status,
        reviewed_by_id = p_reviewer_id,
        decision_comment = p_comment,
        decision_date = NOW()
    WHERE id = p_request_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Заявка с ID % не найдена', p_request_id;
    END IF;
END;
$$;

-- 6. Хранимая процедура регистрации медицинской процедуры с автоматическим переводом статуса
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
    v_ready_id INTEGER;
    v_treat_id INTEGER;
BEGIN
    INSERT INTO medical_records (animal_id, vet_id, visit_date, procedure_type, diagnosis, treatment, next_visit_date)
    VALUES (p_animal_id, p_vet_id, CURRENT_DATE, p_procedure_type, p_diagnosis, p_treatment, p_next_visit);

    IF p_mark_ready THEN
        SELECT id INTO v_ready_id FROM animal_statuses WHERE name = 'Готов к пристройству';
        UPDATE animals SET status_id = v_ready_id WHERE id = p_animal_id;
    ELSIF p_procedure_type = 'Лечение' THEN
        SELECT id INTO v_treat_id FROM animal_statuses WHERE name = 'На лечении';
        UPDATE animals SET status_id = v_treat_id WHERE id = p_animal_id;
    END IF;
END;
$$;
