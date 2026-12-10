from datetime import date, time, timedelta
from app import create_app, db
from app.models import Species, Breed, AnimalStatus, Cage, User, Animal, MedicalRecord, Vaccination, AdoptionRequest, Schedule

app = create_app()

with app.app_context():
    db.create_all()

    # 1. Виды животных
    species_names = ['Собака', 'Кошка', 'Птица', 'Грызун']
    species_map = {}
    for s_name in species_names:
        sp = db.session.scalar(db.select(Species).where(Species.name == s_name))
        if not sp:
            sp = Species(name=s_name)
            db.session.add(sp)
            db.session.flush()
        species_map[s_name] = sp

    # 2. Породы
    breeds_data = [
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
    ]
    breeds_map = {}
    for b_name, sp_name in breeds_data:
        br = db.session.scalar(db.select(Breed).where(Breed.name == b_name))
        if not br:
            br = Breed(name=b_name, species_id=species_map[sp_name].id)
            db.session.add(br)
            db.session.flush()
        breeds_map[b_name] = br

    # 3. Статусы животных
    statuses_data = [
        ('На лечении', 'Животное проходит карантин или курс лечения'),
        ('Готов к пристройству', 'Животное здорово, привито и готово к передаче владельцу'),
        ('Забронирован', 'Заявка одобрена, оформляется передача питомца'),
        ('Пристроен', 'Животное передано новому владельцу'),
        ('Выбыл', 'Выбытие по иным причинам'),
    ]
    statuses_map = {}
    for st_name, desc in statuses_data:
        st = db.session.scalar(db.select(AnimalStatus).where(AnimalStatus.name == st_name))
        if not st:
            st = AnimalStatus(name=st_name, description=desc)
            db.session.add(st)
            db.session.flush()
        statuses_map[st_name] = st

    # 4. Вольеры
    cages_data = [
        ('A-01', 'Восточное крыло, сектор А', 4),
        ('A-02', 'Восточное крыло, сектор А', 4),
        ('B-01', 'Западное крыло, сектор Б', 6),
        ('C-01', 'Карантинный блок', 3),
    ]
    cages_map = {}
    for code, loc, cap in cages_data:
        cg = db.session.scalar(db.select(Cage).where(Cage.code == code))
        if not cg:
            cg = Cage(code=code, location=loc, capacity=cap, current_occupancy=0)
            db.session.add(cg)
            db.session.flush()
        cages_map[code] = cg

    # 5. Пользователи (администратор, ветеринар, волонтёр, потенциальный владелец)
    users_data = [
        ('admin', 'Смирнов Алексей Викторович', 'admin@shelter.ru', '+79001112233', 'г. Оренбург, ул. Советская, 10', 'admin', 'admin123'),
        ('vet_ivanova', 'Иванова Мария Сергеевна', 'vet@shelter.ru', '+79002223344', 'г. Оренбург, ул. Чкалова, 24', 'staff', 'staff123'),
        ('vol_petrov', 'Петров Дмитрий Андреевич', 'vol@shelter.ru', '+79003334455', 'г. Оренбург, пр. Победы, 55', 'volunteer', 'vol123'),
        ('adopter_kuz', 'Кузнецова Елена Николаевна', 'elena@mail.ru', '+79004445566', 'г. Оренбург, ул. Салмышская, 18', 'adopter', 'user123'),
    ]
    users_map = {}
    for uname, fname, email, phone, addr, role, pwd in users_data:
        u = db.session.scalar(db.select(User).where(User.username == uname))
        if not u:
            u = User(username=uname, full_name=fname, email=email, phone=phone, address=addr, role=role)
            u.set_password(pwd)
            db.session.add(u)
            db.session.flush()
        users_map[uname] = u

    # 6. Тестовые животные
    if not db.session.scalar(db.select(Animal)):
        animals_sample = [
            Animal(
                name='Рекс', species_id=species_map['Собака'].id, breed_id=breeds_map['Немецкая овчарка'].id,
                age_months=24, gender='Самец', color='Чепрачный', arrival_date=date.today() - timedelta(days=15),
                status_id=statuses_map['Готов к пристройству'].id, cage_id=cages_map['A-01'].id,
                curator_id=users_map['vet_ivanova'].id,
                description='Активный, дружелюбный пёс, знает базовые команды, привит.'
            ),
            Animal(
                name='Мурка', species_id=species_map['Кошка'].id, breed_id=breeds_map['Сибирская кошка'].id,
                age_months=14, gender='Самка', color='Трёхцветная', arrival_date=date.today() - timedelta(days=10),
                status_id=statuses_map['Готов к пристройству'].id, cage_id=cages_map['B-01'].id,
                curator_id=users_map['vol_petrov'].id,
                description='Ласковая и спокойная кошка, приучена к лотку.'
            ),
            Animal(
                name='Барон', species_id=species_map['Собака'].id, breed_id=breeds_map['Лабрадор-ретривер'].id,
                age_months=36, gender='Самец', color='Палевый', arrival_date=date.today() - timedelta(days=5),
                status_id=statuses_map['На лечении'].id, cage_id=cages_map['C-01'].id,
                curator_id=users_map['vet_ivanova'].id,
                description='Проходит плановую обработку и восстановление после травмы лапы.'
            ),
            Animal(
                name='Симба', species_id=species_map['Кошка'].id, breed_id=breeds_map['Мейн-кун'].id,
                age_months=18, gender='Самец', color='Рыжий', arrival_date=date.today() - timedelta(days=20),
                status_id=statuses_map['Готов к пристройству'].id, cage_id=cages_map['B-01'].id,
                curator_id=users_map['vol_petrov'].id,
                description='Крупный пушистый кот, любит внимание, стерилизован.'
            ),
        ]
        for a in animals_sample:
            db.session.add(a)
            if a.cage_id:
                c = db.session.get(Cage, a.cage_id)
                c.current_occupancy += 1
        db.session.flush()

        # Медицинские записи и вакцинация
        db.session.add(Vaccination(
            animal_id=animals_sample[0].id, vet_id=users_map['vet_ivanova'].id,
            vaccine_name='Нобивак DHPPi + Rabies', vaccination_date=date.today() - timedelta(days=12),
            next_due_date=date.today() + timedelta(days=353)
        ))
        db.session.add(MedicalRecord(
            animal_id=animals_sample[0].id, vet_id=users_map['vet_ivanova'].id,
            procedure_type='Осмотр', diagnosis='Клинически здоров',
            treatment='Проведена комплексная вакцинация и обработка от паразитов'
        ))
        db.session.add(Schedule(
            user_id=users_map['vol_petrov'].id, shift_date=date.today(),
            start_time=time(9, 0), end_time=time(15, 0),
            task_description='Выгул собак сектора А и уборка вольеров'
        ))
        db.session.add(AdoptionRequest(
            animal_id=animals_sample[1].id, adopter_id=users_map['adopter_kuz'].id,
            housing_conditions='Трёхкомнатная квартира, сетки-антикошка на окнах',
            experience_notes='Ранее содержала двух кошек на протяжении 12 лет'
        ))

    db.session.commit()
    print('База данных АИС «Приют для животных» успешно инициализирована и наполнена тестовыми данными!')
