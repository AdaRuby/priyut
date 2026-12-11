from datetime import date, time, timedelta
from typing import Dict, Tuple

from shelter_core import build_application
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

INITIAL_SPECIES = ('Собака', 'Кошка', 'Птица', 'Грызун')

INITIAL_BREEDS = (
    ('Лабрадор-ретривер', 'Собака'),
    ('Немецкая овчарка', 'Собака'),
    ('Дворняга (метис)', 'Собака'),
    ('Хаски', 'Собака'),
    ('Беспородный', 'Кошка'),
    ('Британская короткошёрстная', 'Кошка'),
    ('Мейн-кун', 'Кошка'),
    ('Сибирская кошка', 'Кошка'),
    ('Европейская короткошёрстная', 'Кошка'),
    ('Волнистый попугай', 'Птица'),
    ('Декоративный кролик', 'Грызун'),
)

INITIAL_STATUSES = (
    ('На лечении', 'Животное проходит карантин или курс лечения'),
    ('Готов к пристройству', 'Животное здорово, привито и готово к передаче владельцу'),
    ('Забронирован', 'Заявка одобрена, оформляется передача питомца'),
    ('Пристроен', 'Животное передано новому владельцу'),
    ('Выбыл', 'Выбытие по иным причинам'),
)

INITIAL_CAGES = (
    ('A-01', 'Восточное крыло, сектор А', 4),
    ('A-02', 'Восточное крыло, сектор А', 4),
    ('B-01', 'Западное крыло, сектор Б', 6),
    ('C-01', 'Карантинный блок', 3),
)

INITIAL_USERS = (
    ('admin', 'Смирнов Алексей Викторович', 'admin@shelter.ru', '+79001112233', 'г. Оренбург, ул. Советская, 10', 'admin', 'admin123'),
    ('vet_ivanova', 'Иванова Мария Сергеевна', 'vet@shelter.ru', '+79002223344', 'г. Оренбург, ул. Чкалова, 24', 'staff', 'staff123'),
    ('vol_petrov', 'Петров Дмитрий Андреевич', 'vol@shelter.ru', '+79003334455', 'г. Оренбург, пр. Победы, 55', 'volunteer', 'vol123'),
    ('adopter_kuz', 'Кузнецова Елена Николаевна', 'elena@mail.ru', '+79004445566', 'г. Оренбург, ул. Салмышская, 18', 'adopter', 'user123'),
)


def populate_lookups() -> Tuple[Dict[str, Species], Dict[Tuple[str, str], Breed], Dict[str, AnimalStatus], Dict[str, Cage], Dict[str, User]]:
    species_idx: Dict[str, Species] = {}
    for title in INITIAL_SPECIES:
        row = database.session.scalar(database.select(Species).where(Species.name == title))
        if not row:
            row = Species(name=title)
            database.session.add(row)
            database.session.flush()
        species_idx[title] = row

    breeds_idx: Dict[Tuple[str, str], Breed] = {}
    for breed_title, sp_title in INITIAL_BREEDS:
        sp_id = species_idx[sp_title].id
        row = database.session.scalar(
            database.select(Breed).where(Breed.name == breed_title, Breed.species_id == sp_id)
        )
        if not row:
            row = Breed(name=breed_title, species_id=sp_id)
            database.session.add(row)
            database.session.flush()
        breeds_idx[(breed_title, sp_title)] = row

    statuses_idx: Dict[str, AnimalStatus] = {}
    for st_title, st_desc in INITIAL_STATUSES:
        row = database.session.scalar(database.select(AnimalStatus).where(AnimalStatus.name == st_title))
        if not row:
            row = AnimalStatus(name=st_title, description=st_desc)
            database.session.add(row)
            database.session.flush()
        statuses_idx[st_title] = row

    cages_idx: Dict[str, Cage] = {}
    for code_val, zone_val, cap_val in INITIAL_CAGES:
        row = database.session.scalar(database.select(Cage).where(Cage.code == code_val))
        if not row:
            row = Cage(code=code_val, location=zone_val, capacity=cap_val, current_occupancy=0)
            database.session.add(row)
            database.session.flush()
        cages_idx[code_val] = row

    users_idx: Dict[str, User] = {}
    for uname, fio, mail, tel, addr, role_code, raw_pwd in INITIAL_USERS:
        row = database.session.scalar(database.select(User).where(User.username == uname))
        if not row:
            row = User(username=uname, full_name=fio, email=mail, phone=tel, address=addr, role=role_code)
            row.assign_password(raw_pwd)
            database.session.add(row)
            database.session.flush()
        users_idx[uname] = row

    return species_idx, breeds_idx, statuses_idx, cages_idx, users_idx


def populate_demo_records(species_idx, breeds_idx, statuses_idx, cages_idx, users_idx) -> None:
    if database.session.scalar(database.select(Animal)):
        return

    today_dt = date.today()
    demo_pets = [
        Animal(
            name='Рекс',
            species_id=species_idx['Собака'].id,
            breed_id=breeds_idx[('Немецкая овчарка', 'Собака')].id,
            age_months=24,
            gender='Самец',
            color='Чепрачный',
            arrival_date=today_dt - timedelta(days=15),
            status_id=statuses_idx['Готов к пристройству'].id,
            cage_id=cages_idx['A-01'].id,
            curator_id=users_idx['vet_ivanova'].id,
            description='Активный, дружелюбный пёс, знает базовые команды, привит.',
        ),
        Animal(
            name='Мурка',
            species_id=species_idx['Кошка'].id,
            breed_id=breeds_idx[('Сибирская кошка', 'Кошка')].id,
            age_months=14,
            gender='Самка',
            color='Трёхцветная',
            arrival_date=today_dt - timedelta(days=10),
            status_id=statuses_idx['Готов к пристройству'].id,
            cage_id=cages_idx['B-01'].id,
            curator_id=users_idx['vol_petrov'].id,
            description='Ласковая и спокойная кошка, приучена к лотку.',
        ),
        Animal(
            name='Барон',
            species_id=species_idx['Собака'].id,
            breed_id=breeds_idx[('Лабрадор-ретривер', 'Собака')].id,
            age_months=36,
            gender='Самец',
            color='Палевый',
            arrival_date=today_dt - timedelta(days=5),
            status_id=statuses_idx['На лечении'].id,
            cage_id=cages_idx['C-01'].id,
            curator_id=users_idx['vet_ivanova'].id,
            description='Проходит плановую обработку и восстановление после травмы лапы.',
        ),
        Animal(
            name='Симба',
            species_id=species_idx['Кошка'].id,
            breed_id=breeds_idx[('Мейн-кун', 'Кошка')].id,
            age_months=18,
            gender='Самец',
            color='Рыжий',
            arrival_date=today_dt - timedelta(days=20),
            status_id=statuses_idx['Готов к пристройству'].id,
            cage_id=cages_idx['B-01'].id,
            curator_id=users_idx['vol_petrov'].id,
            description='Крупный пушистый кот, любит внимание, стерилизован.',
        ),
    ]

    for pet in demo_pets:
        database.session.add(pet)
        if pet.cage_id:
            enclosure = database.session.get(Cage, pet.cage_id)
            enclosure.current_occupancy += 1
    database.session.flush()

    database.session.add_all([
        Vaccination(
            animal_id=demo_pets[0].id,
            vet_id=users_idx['vet_ivanova'].id,
            vaccine_name='Нобивак DHPPi + Rabies',
            vaccination_date=today_dt - timedelta(days=12),
            next_due_date=today_dt + timedelta(days=353),
        ),
        MedicalRecord(
            animal_id=demo_pets[0].id,
            vet_id=users_idx['vet_ivanova'].id,
            procedure_type='Осмотр',
            diagnosis='Клинически здоров',
            treatment='Проведена комплексная вакцинация и обработка от паразитов',
        ),
        Schedule(
            user_id=users_idx['vol_petrov'].id,
            shift_date=today_dt,
            start_time=time(9, 0),
            end_time=time(15, 0),
            task_description='Выгул собак сектора А и уборка вольеров',
        ),
        AdoptionRequest(
            animal_id=demo_pets[1].id,
            adopter_id=users_idx['adopter_kuz'].id,
            housing_conditions='Трёхкомнатная квартира, сетки-антикошка на окнах',
            experience_notes='Ранее содержала двух кошек на протяжении 12 лет',
        ),
    ])


def seed_all() -> None:
    app = build_application()
    with app.app_context():
        database.create_all()
        lookups = populate_lookups()
        populate_demo_records(*lookups)
        database.session.commit()
        print('Инициализация таблиц и тестовых записей БД успешно завершена.')


if __name__ == '__main__':
    seed_all()
