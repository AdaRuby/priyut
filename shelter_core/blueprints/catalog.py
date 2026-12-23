from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import DBAPIError, IntegrityError

from shelter_core.entities import (
    AdoptionRequest,
    Animal,
    AnimalStatus,
    Breed,
    Cage,
    User,
    MedicalRecord,
    Species,
    Vaccination,
)
from shelter_core.extensions import database

catalog_bp = Blueprint('catalog', __name__)


@catalog_bp.route('/')
@catalog_bp.route('/index')
def home():
    chosen_species = request.args.get('species_id', type=int)
    chosen_breed = request.args.get('breed_id', type=int) if chosen_species else None
    ready_filter = request.args.get('available', default='1')

    query = database.select(Animal).join(AnimalStatus)
    if ready_filter == '1':
        query = query.where(AnimalStatus.name == 'Готов к пристройству')
    if chosen_species:
        query = query.where(Animal.species_id == chosen_species)
    if chosen_breed:
        query = query.where(Animal.breed_id == chosen_breed)

    pets = database.session.scalars(query.order_by(Animal.arrival_date.desc())).all()
    all_species = database.session.scalars(database.select(Species).order_by(Species.name)).all()
    all_breeds = database.session.scalars(database.select(Breed).order_by(Breed.name)).all()

    return render_template(
        'catalog/home.html',
        animals=pets,
        species_list=all_species,
        breeds_list=all_breeds,
        selected_species=chosen_species,
        selected_breed=chosen_breed,
        only_available=ready_filter,
    )


@catalog_bp.route('/animal/<int:pet_id>')
def pet_card(pet_id: int):
    pet = database.session.get(Animal, pet_id)
    if pet is None:
        abort(404)

    medical_history = database.session.scalars(
        database.select(MedicalRecord)
        .where(MedicalRecord.animal_id == pet_id)
        .order_by(MedicalRecord.visit_date.desc())
    ).all()

    vaccine_history = database.session.scalars(
        database.select(Vaccination)
        .where(Vaccination.animal_id == pet_id)
        .order_by(Vaccination.vaccination_date.desc())
    ).all()

    staff = current_user.is_authenticated and current_user.has_shelter_access
    return render_template(
        'catalog/pet_card.html',
        animal=pet,
        statuses=database.session.scalars(database.select(AnimalStatus)).all() if staff else [],
        cages=database.session.scalars(database.select(Cage).order_by(Cage.code)).all() if staff else [],
        curators=database.session.scalars(
            database.select(User).where(User.role.in_(['staff', 'volunteer'])).order_by(User.full_name)
        ).all() if staff and current_user.has_admin_rights else [],
        med_records=medical_history,
        vaccinations=vaccine_history,
    )


@catalog_bp.route('/adopt/<int:pet_id>', methods=['POST'])
@login_required
def submit_adoption(pet_id: int):
    if current_user.role != 'adopter':
        abort(403)

    pet = database.session.get(Animal, pet_id)
    if pet is None:
        abort(404)

    conditions_text = request.form.get('housing_conditions', '').strip()
    experience_text = request.form.get('experience_notes', '').strip()

    if not conditions_text:
        flash('Необходимо заполнить поле жилищных условий.', 'danger')
        return redirect(url_for('catalog.pet_card', pet_id=pet_id))

    if pet.status.name != 'Готов к пристройству':
        flash('Выбранный питомец в данный момент недоступен для подачи заявки.', 'warning')
        return redirect(url_for('catalog.pet_card', pet_id=pet_id))

    duplicate_req = database.session.scalar(
        database.select(AdoptionRequest).where(
            AdoptionRequest.animal_id == pet_id,
            AdoptionRequest.adopter_id == current_user.id,
            AdoptionRequest.status == 'На рассмотрении',
        )
    )
    if duplicate_req:
        flash('Ваша заявка на этого питомца уже находится на рассмотрении.', 'info')
        return redirect(url_for('catalog.my_applications'))

    try:
        application = AdoptionRequest(
            animal_id=pet_id,
            adopter_id=current_user.id,
            housing_conditions=conditions_text,
            experience_notes=experience_text,
        )
        database.session.add(application)
        database.session.commit()
        flash('Заявка на пристройство успешно зарегистрирована!', 'success')
    except (IntegrityError, DBAPIError):
        database.session.rollback()
        flash('Ошибка при оформлении заявки: проверьте доступность животного.', 'danger')

    return redirect(url_for('catalog.my_applications'))


@catalog_bp.route('/profile')
@login_required
def my_applications():
    if current_user.role != 'adopter':
        abort(403)

    user_requests = database.session.scalars(
        database.select(AdoptionRequest)
        .where(AdoptionRequest.adopter_id == current_user.id)
        .order_by(AdoptionRequest.request_date.desc())
    ).all()
    return render_template('catalog/my_applications.html', requests=user_requests)
