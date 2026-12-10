from datetime import datetime, date, timedelta
from flask import render_template, request, flash, redirect, url_for, abort
from flask_login import login_required, current_user
from sqlalchemy import func, case
from app import db
from app.admin import bp
from app.models import Animal, Species, Breed, AnimalStatus, Cage, User, AdoptionRequest, MedicalRecord, Vaccination, Schedule

@bp.before_request
def check_staff_access():
    if not current_user.is_authenticated or current_user.role not in ('admin', 'staff', 'volunteer'):
        flash('Доступ разрешён только сотрудникам и волонтёрам приюта.', 'danger')
        return redirect(url_for('main.index'))
    # Панель управления (/admin/ и /admin/dashboard) доступна только администратору
    if request.endpoint == 'admin.dashboard' and current_user.role != 'admin':
        flash('Доступ к панели управления разрешён только администратору.', 'danger')
        return redirect(url_for('admin.animals_list'))

@bp.route('/')
@bp.route('/dashboard')
@login_required
def dashboard():
    today = date.today()
    date_from_str = request.args.get('date_from', (today - timedelta(days=30)).isoformat())
    date_to_str = request.args.get('date_to', today.isoformat())

    try:
        date_from = date.fromisoformat(date_from_str)
        date_to = date.fromisoformat(date_to_str)
    except ValueError:
        date_from = today - timedelta(days=30)
        date_to = today

    # 1. Отчёт о поступивших и пристроенных за период
    arrived_period = db.session.scalar(
        db.select(func.count(Animal.id)).where(Animal.arrival_date.between(date_from, date_to))
    ) or 0
    adopted_period = db.session.scalar(
        db.select(func.count(AdoptionRequest.id)).where(
            AdoptionRequest.status == 'Одобрена',
            func.date(AdoptionRequest.decision_date).between(date_from, date_to)
        )
    ) or 0

    # 2. Востребованные породы по заявкам за период
    popular_breeds = db.session.execute(
        db.select(
            Species.name.label('species_name'),
            Breed.name.label('breed_name'),
            func.count(AdoptionRequest.id).label('req_count')
        )
        .select_from(AdoptionRequest)
        .join(Animal, AdoptionRequest.animal_id == Animal.id)
        .join(Breed, Animal.breed_id == Breed.id)
        .join(Species, Breed.species_id == Species.id)
        .where(func.date(AdoptionRequest.request_date).between(date_from, date_to))
        .group_by(Species.name, Breed.name)
        .order_by(func.count(AdoptionRequest.id).desc())
        .limit(5)
    ).all()

    # 3. Загруженность вольеров приюта
    cages = db.session.scalars(db.select(Cage).order_by(Cage.code)).all()
    cage_stats = []
    for c in cages:
        pct = round((c.current_occupancy / c.capacity) * 100, 1) if c.capacity else 0
        cage_stats.append({
            'code': c.code,
            'location': c.location,
            'occupancy': c.current_occupancy,
            'capacity': c.capacity,
            'percent': pct
        })

    # 4. Нагрузка на сотрудников и волонтёров
    staff_load = db.session.execute(
        db.select(
            User.full_name,
            User.role,
            func.count(func.distinct(Animal.id)).label('animals_count'),
            func.count(func.distinct(Schedule.id)).label('shifts_count')
        )
        .select_from(User)
        .outerjoin(Animal, Animal.curator_id == User.id)
        .outerjoin(Schedule, Schedule.user_id == User.id)
        .where(User.role.in_(['staff', 'volunteer']))
        .group_by(User.id, User.full_name, User.role)
        .order_by(func.count(func.distinct(Animal.id)).desc())
    ).all()

    pending_requests_count = db.session.scalar(
        db.select(func.count(AdoptionRequest.id)).where(AdoptionRequest.status == 'На рассмотрении')
    ) or 0

    return render_template(
        'admin/dashboard.html',
        date_from=date_from.isoformat(),
        date_to=date_to.isoformat(),
        arrived_period=arrived_period,
        adopted_period=adopted_period,
        popular_breeds=popular_breeds,
        cage_stats=cage_stats,
        staff_load=staff_load,
        pending_requests_count=pending_requests_count
    )

@bp.route('/animals')
@login_required
def animals_list():
    animals = db.session.scalars(db.select(Animal).order_by(Animal.id.desc())).all()
    return render_template('admin/animals_list.html', animals=animals)

@bp.route('/animal/add', methods=['GET', 'POST'])
@login_required
def add_animal():
    species_list = db.session.scalars(db.select(Species)).all()
    breeds_list = db.session.scalars(db.select(Breed)).all()
    statuses = db.session.scalars(db.select(AnimalStatus)).all()
    cages = db.session.scalars(db.select(Cage)).all()
    curators = db.session.scalars(db.select(User).where(User.role.in_(['staff', 'volunteer']))).all()

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        species_id = request.form.get('species_id', type=int)
        breed_id = request.form.get('breed_id', type=int)
        age_months = request.form.get('age_months', type=int)
        gender = request.form.get('gender', '').strip()
        color = request.form.get('color', '').strip()
        status_id = request.form.get('status_id', type=int)
        cage_id = request.form.get('cage_id', type=int) or None
        curator_id = request.form.get('curator_id', type=int) or None
        description = request.form.get('description', '').strip()

        if not name or age_months is None or age_months < 0:
            flash('Проверьте корректность имени и возраста питомца.', 'danger')
            return redirect(request.url)

        if cage_id:
            cage = db.session.get(Cage, cage_id)
            if cage and cage.current_occupancy >= cage.capacity:
                flash(f'Ошибка: вольер {cage.code} полностью заполнен!', 'danger')
                return redirect(request.url)
            if cage:
                cage.current_occupancy += 1

        animal = Animal(
            name=name,
            species_id=species_id,
            breed_id=breed_id,
            age_months=age_months,
            gender=gender,
            color=color,
            status_id=status_id,
            cage_id=cage_id,
            curator_id=curator_id,
            description=description
        )
        db.session.add(animal)
        db.session.commit()
        flash('Карточка животного успешно зарегистрирована в системе.', 'success')
        return redirect(url_for('admin.animals_list'))

    return render_template(
        'admin/add_animal.html',
        species_list=species_list,
        breeds_list=breeds_list,
        statuses=statuses,
        cages=cages,
        curators=curators
    )

@bp.route('/animal/<int:id>/medical', methods=['POST'])
@login_required
def add_medical(id):
    if current_user.role not in ('admin', 'staff'):
        flash('Заполнять медицинские документы могут только администратор или ветеринарный врач.', 'danger')
        return redirect(url_for('main.animal_detail', id=id))
    animal = db.session.get(Animal, id)
    if animal is None:
        abort(404)

    procedure_type = request.form.get('procedure_type', 'Осмотр')
    diagnosis = request.form.get('diagnosis', '').strip()
    treatment = request.form.get('treatment', '').strip()
    mark_ready = request.form.get('mark_ready') == '1'

    record = MedicalRecord(
        animal_id=id,
        vet_id=current_user.id,
        procedure_type=procedure_type,
        diagnosis=diagnosis,
        treatment=treatment
    )
    db.session.add(record)

    if procedure_type == 'Вакцинация':
        vaccine_name = request.form.get('vaccine_name', 'Комплексная вакцина').strip()
        vac = Vaccination(animal_id=id, vet_id=current_user.id, vaccine_name=vaccine_name)
        db.session.add(vac)

    if mark_ready:
        ready_status = db.session.scalar(db.select(AnimalStatus).where(AnimalStatus.name == 'Готов к пристройству'))
        if ready_status:
            animal.status_id = ready_status.id

    db.session.commit()
    flash('Медицинская запись успешно добавлена в карту питомца.', 'success')
    return redirect(url_for('main.animal_detail', id=id))

@bp.route('/requests')
@login_required
def requests_list():
    requests = db.session.scalars(
        db.select(AdoptionRequest).order_by(AdoptionRequest.request_date.desc())
    ).all()
    return render_template('admin/requests_list.html', requests=requests)

@bp.route('/request/<int:id>/decide', methods=['POST'])
@login_required
def decide_request(id):
    if current_user.role not in ('admin', 'staff'):
        flash('Только администратор или сотрудник может принимать решение по заявкам.', 'danger')
        return redirect(url_for('admin.requests_list'))

    req = db.session.get(AdoptionRequest, id)
    if req is None:
        abort(404)

    decision = request.form.get('decision')
    comment = request.form.get('decision_comment', '').strip()

    if decision not in ('Одобрена', 'Отклонена'):
        flash('Некорректный статус решения.', 'danger')
        return redirect(url_for('admin.requests_list'))

    req.status = decision
    req.reviewed_by_id = current_user.id
    req.decision_comment = comment
    req.decision_date = datetime.utcnow()

    if decision == 'Одобрена':
        adopted_status = db.session.scalar(db.select(AnimalStatus).where(AnimalStatus.name == 'Пристроен'))
        if adopted_status:
            req.animal.status_id = adopted_status.id
        if req.animal.cage:
            req.animal.cage.current_occupancy = max(req.animal.cage.current_occupancy - 1, 0)
            req.animal.cage_id = None

        other_reqs = db.session.scalars(
            db.select(AdoptionRequest).where(
                AdoptionRequest.animal_id == req.animal_id,
                AdoptionRequest.id != req.id,
                AdoptionRequest.status == 'На рассмотрении'
            )
        ).all()
        for other in other_reqs:
            other.status = 'Отклонена'
            other.decision_comment = 'Питомец пристроен другому владельцу'
            other.decision_date = datetime.utcnow()

    db.session.commit()
    flash(f'Статус заявки №{req.id} обновлён: {decision}.', 'success')
    return redirect(url_for('admin.requests_list'))
