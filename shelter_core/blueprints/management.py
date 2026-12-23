from datetime import date, timedelta
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import func
from sqlalchemy.exc import DBAPIError
from flask_login import current_user, login_required

from shelter_core.entities import (
    AdoptionRequest,
    Animal,
    AnimalStatus,
    Breed,
    Cage,
    Species,
    User,
)
from shelter_core.extensions import database
from shelter_core.services.shelter_ops import (
    compute_shelter_analytics,
    record_medical_event,
    register_new_pet,
    resolve_adoption_application,
)

management_bp = Blueprint('management', __name__)


@management_bp.before_request
def verify_permissions():
    if not current_user.is_authenticated or not current_user.has_shelter_access:
        flash('Доступ к служебному разделу разрешён только сотрудникам и волонтёрам.', 'danger')
        return redirect(url_for('catalog.home'))

    if request.endpoint == 'management.overview' and not current_user.has_admin_rights:
        flash('Доступ к панели управления разрешён только администратору.', 'danger')
        return redirect(url_for('management.pets_registry'))


@management_bp.route('/')
@management_bp.route('/dashboard')
@login_required
def overview():
    current_day = date.today()
    start_raw = request.args.get('date_from', (current_day - timedelta(days=30)).isoformat())
    end_raw = request.args.get('date_to', current_day.isoformat())

    try:
        date_from = date.fromisoformat(start_raw)
        date_to = date.fromisoformat(end_raw)
    except ValueError:
        date_from = current_day - timedelta(days=30)
        date_to = current_day

    report_data = compute_shelter_analytics(date_from, date_to)
    return render_template(
        'staff/overview.html',
        date_from=date_from.isoformat(),
        date_to=date_to.isoformat(),
        **report_data,
    )


@management_bp.route('/animals')
@login_required
def pets_registry():
    pets = database.session.scalars(database.select(Animal).order_by(Animal.id.desc())).all()
    return render_template('staff/pets_registry.html', animals=pets)


@management_bp.route('/animal/add', methods=['GET', 'POST'])
@login_required
def create_pet():
    if request.method == 'POST':
        pet_name = request.form.get('name', '').strip()
        age_val = request.form.get('age_months', type=int)

        if not pet_name or age_val is None or age_val < 0:
            flash('Проверьте корректность клички и возраста животного.', 'danger')
            return redirect(request.url)

        payload = {
            'name': pet_name,
            'species_id': request.form.get('species_id', type=int),
            'breed_id': request.form.get('breed_id', type=int),
            'age_months': age_val,
            'gender': request.form.get('gender', '').strip(),
            'color': request.form.get('color', '').strip(),
            'status_id': request.form.get('status_id', type=int),
            'cage_id': request.form.get('cage_id', type=int) or None,
            'curator_id': selected_curator(),
            'description': request.form.get('description', '').strip(),
        }

        created, msg = register_new_pet(payload)
        flash(msg, 'success' if created else 'danger')
        if not created:
            return redirect(request.url)
        return redirect(url_for('management.pets_registry'))

    return render_template(
        'staff/create_pet.html',
        species_list=database.session.scalars(database.select(Species)).all(),
        breeds_list=database.session.scalars(database.select(Breed)).all(),
        statuses=database.session.scalars(database.select(AnimalStatus)).all(),
        cages=database.session.scalars(database.select(Cage)).all(),
        curators=database.session.scalars(
            database.select(User).where(User.role.in_(['staff', 'volunteer']))
        ).all(),
    )


def selected_curator():
    if not request.form.get('curator_id'):
        return None
    if not current_user.has_admin_rights:
        abort(403)
    curator_id = request.form.get('curator_id', type=int)
    curator = database.session.get(User, curator_id) if curator_id else None
    if not curator or curator.role not in ('staff', 'volunteer'):
        abort(400)
    return curator.id


@management_bp.route('/animal/<int:pet_id>/update', methods=['POST'])
@login_required
def update_pet(pet_id: int):
    pet = database.session.get(Animal, pet_id, with_for_update=True)
    if pet is None:
        abort(404)
    if 'curator_id' in request.form:
        if not current_user.has_admin_rights:
            abort(403)
        pet.curator_id = selected_curator()

    status_id = request.form.get('status_id', type=int)
    if not status_id or not database.session.get(AnimalStatus, status_id):
        abort(400)
    cage_id = request.form.get('cage_id', type=int)
    if request.form['cage_id'] and not cage_id:
        abort(400)

    card = url_for('catalog.pet_card', pet_id=pet_id)
    try:
        pet.status_id = status_id
        if cage_id != pet.cage_id:
            cages = database.session.scalars(
                database.select(Cage).where(Cage.id.in_([pet.cage_id, cage_id]))
                .order_by(Cage.id).with_for_update()
            ).all()
            target = next((c for c in cages if c.id == cage_id), None)
            if cage_id and not target:
                abort(400)
            if target and target.current_occupancy >= target.capacity:
                database.session.rollback()
                flash('В выбранном вольере нет свободных мест.', 'warning')
                return redirect(card)
            pet.cage_id = cage_id
            database.session.flush()
            # Учитываем и базы с триггером заполненности, и базы из init_database.py.
            for cage in cages:
                cage.current_occupancy = database.session.scalar(
                    database.select(func.count(Animal.id)).where(Animal.cage_id == cage.id)
                )
        database.session.commit()
        flash('Данные питомца обновлены.', 'success')
    except DBAPIError:
        database.session.rollback()
        flash('Не удалось сохранить изменения. Проверьте данные питомца.', 'danger')
    return redirect(card)


@management_bp.route('/animal/<int:pet_id>/medical', methods=['POST'])
@login_required
def store_medical_record(pet_id: int):
    if not current_user.has_medical_rights:
        flash('Вносить медицинские записи могут только администратор или ветеринар.', 'danger')
        return redirect(url_for('catalog.pet_card', pet_id=pet_id))

    pet = database.session.get(Animal, pet_id)
    if pet is None:
        abort(404)

    record_medical_event(
        animal=pet,
        vet_id=current_user.id,
        procedure_type=request.form.get('procedure_type', 'Осмотр'),
        diagnosis=request.form.get('diagnosis', '').strip(),
        treatment=request.form.get('treatment', '').strip(),
        vaccine_name=request.form.get('vaccine_name', '').strip(),
        mark_ready=request.form.get('mark_ready') == '1',
    )
    flash('Сведения о медицинской процедуре сохранены в карту.', 'success')
    return redirect(url_for('catalog.pet_card', pet_id=pet_id))


@management_bp.route('/requests')
@login_required
def applications_queue():
    apps = database.session.scalars(
        database.select(AdoptionRequest).order_by(AdoptionRequest.request_date.desc())
    ).all()
    return render_template('staff/applications_queue.html', requests=apps)


@management_bp.route('/request/<int:req_id>/decide', methods=['POST'])
@login_required
def review_application(req_id: int):
    if not current_user.has_medical_rights:
        flash('Принимать решение по заявкам могут только администратор или сотрудник.', 'danger')
        return redirect(url_for('management.applications_queue'))

    application = database.session.get(AdoptionRequest, req_id)
    if application is None:
        abort(404)

    verdict = request.form.get('decision')
    if verdict not in ('Одобрена', 'Отклонена'):
        flash('Указан недопустимый статус решения.', 'danger')
        return redirect(url_for('management.applications_queue'))

    note = request.form.get('decision_comment', '').strip()
    resolve_adoption_application(application, current_user.id, verdict, note)
    flash(f'Решение по заявке №{application.id} сохранено: {verdict}.', 'success')
    return redirect(url_for('management.applications_queue'))
