from datetime import date, datetime
from typing import Any, Dict, Optional, Tuple

from sqlalchemy import func

from shelter_core.entities import (
    AdoptionRequest,
    Animal,
    AnimalStatus,
    Breed,
    Cage,
    MedicalRecord,
    Schedule,
    Species,
    User,
    Vaccination,
)
from shelter_core.extensions import database


def compute_shelter_analytics(period_start: date, period_end: date) -> Dict[str, Any]:
    """Сбор сводной аналитики приюта за указанный интервал дат."""
    arrived_total = (
        database.session.scalar(
            database.select(func.count(Animal.id)).where(
                Animal.arrival_date.between(period_start, period_end)
            )
        )
        or 0
    )

    adopted_total = (
        database.session.scalar(
            database.select(func.count(AdoptionRequest.id)).where(
                AdoptionRequest.status == 'Одобрена',
                func.date(AdoptionRequest.decision_date).between(period_start, period_end),
            )
        )
        or 0
    )

    top_breeds_rows = database.session.execute(
        database.select(
            Species.name.label('species_name'),
            Breed.name.label('breed_name'),
            func.count(AdoptionRequest.id).label('req_count'),
        )
        .select_from(AdoptionRequest)
        .join(Animal, AdoptionRequest.animal_id == Animal.id)
        .join(Breed, Animal.breed_id == Breed.id)
        .join(Species, Breed.species_id == Species.id)
        .where(func.date(AdoptionRequest.request_date).between(period_start, period_end))
        .group_by(Species.name, Breed.name)
        .order_by(func.count(AdoptionRequest.id).desc())
        .limit(5)
    ).all()

    all_cages = database.session.scalars(database.select(Cage).order_by(Cage.code)).all()
    enclosure_metrics = [
        {
            'code': item.code,
            'location': item.location,
            'occupancy': item.current_occupancy,
            'capacity': item.capacity,
            'percent': round((item.current_occupancy / item.capacity) * 100, 1)
            if item.capacity
            else 0,
        }
        for item in all_cages
    ]

    workload_rows = database.session.execute(
        database.select(
            User.full_name,
            User.role,
            func.count(func.distinct(Animal.id)).label('animals_count'),
            func.count(func.distinct(Schedule.id)).label('shifts_count'),
        )
        .select_from(User)
        .outerjoin(Animal, Animal.curator_id == User.id)
        .outerjoin(Schedule, Schedule.user_id == User.id)
        .where(User.role.in_(['staff', 'volunteer']))
        .group_by(User.id, User.full_name, User.role)
        .order_by(func.count(func.distinct(Animal.id)).desc())
    ).all()

    waiting_requests = (
        database.session.scalar(
            database.select(func.count(AdoptionRequest.id)).where(
                AdoptionRequest.status == 'На рассмотрении'
            )
        )
        or 0
    )

    return {
        'arrived_period': arrived_total,
        'adopted_period': adopted_total,
        'popular_breeds': top_breeds_rows,
        'cage_stats': enclosure_metrics,
        'staff_load': workload_rows,
        'pending_requests_count': waiting_requests,
    }


def register_new_pet(form_payload: Dict[str, Any]) -> Tuple[bool, str]:
    """Регистрация карточки поступившего животного с проверкой вместимости вольера."""
    cage_id: Optional[int] = form_payload.get('cage_id')
    if cage_id:
        enclosure = database.session.get(Cage, cage_id)
        if enclosure and enclosure.current_occupancy >= enclosure.capacity:
            return False, f'Вольер {enclosure.code} уже полностью заполнен!'
        if enclosure:
            enclosure.current_occupancy += 1

    pet = Animal(**form_payload)
    database.session.add(pet)
    database.session.commit()
    return True, 'Карточка животного успешно добавлена в реестр приюта.'


def record_medical_event(
    animal: Animal,
    vet_id: int,
    procedure_type: str,
    diagnosis: str,
    treatment: str,
    vaccine_name: str,
    mark_ready: bool,
) -> None:
    """Сохранение ветеринарного осмотра/вакцинации и обновление статуса питомца."""
    entry = MedicalRecord(
        animal_id=animal.id,
        vet_id=vet_id,
        procedure_type=procedure_type,
        diagnosis=diagnosis,
        treatment=treatment,
    )
    database.session.add(entry)

    if procedure_type == 'Вакцинация':
        shot = Vaccination(
            animal_id=animal.id,
            vet_id=vet_id,
            vaccine_name=vaccine_name or 'Комплексная вакцина',
        )
        database.session.add(shot)

    if mark_ready:
        ready_state = database.session.scalar(
            database.select(AnimalStatus).where(AnimalStatus.name == 'Готов к пристройству')
        )
        if ready_state:
            animal.status_id = ready_state.id

    database.session.commit()


def resolve_adoption_application(
    application: AdoptionRequest,
    reviewer_id: int,
    verdict: str,
    note: str,
) -> None:
    """Вынесение решения по заявке на пристройство и освобождение вольера при одобрении."""
    application.status = verdict
    application.reviewed_by_id = reviewer_id
    application.decision_comment = note
    application.decision_date = datetime.utcnow()

    if verdict == 'Одобрена':
        adopted_state = database.session.scalar(
            database.select(AnimalStatus).where(AnimalStatus.name == 'Пристроен')
        )
        if adopted_state:
            application.animal.status_id = adopted_state.id

        if application.animal.cage:
            application.animal.cage.current_occupancy = max(
                application.animal.cage.current_occupancy - 1, 0
            )
            application.animal.cage_id = None

        competing_apps = database.session.scalars(
            database.select(AdoptionRequest).where(
                AdoptionRequest.animal_id == application.animal_id,
                AdoptionRequest.id != application.id,
                AdoptionRequest.status == 'На рассмотрении',
            )
        ).all()
        for item in competing_apps:
            item.status = 'Отклонена'
            item.decision_comment = 'Питомец передан другому владельцу'
            item.decision_date = datetime.utcnow()

    database.session.commit()
