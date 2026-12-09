from flask import render_template, request, flash, redirect, url_for, abort
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError, DBAPIError
from app import db
from app.main import bp
from app.models import Animal, Species, Breed, AnimalStatus, AdoptionRequest, MedicalRecord, Vaccination

@bp.route('/')
@bp.route('/index')
def index():
    species_id = request.args.get('species_id', type=int)
    breed_id = request.args.get('breed_id', type=int)
    only_available = request.args.get('available', default='1')

    stmt = db.select(Animal).join(AnimalStatus)
    if only_available == '1':
        stmt = stmt.where(AnimalStatus.name == 'Готов к пристройству')
    if species_id:
        stmt = stmt.where(Animal.species_id == species_id)
    if breed_id:
        stmt = stmt.where(Animal.breed_id == breed_id)

    animals = db.session.scalars(stmt.order_by(Animal.arrival_date.desc())).all()
    species_list = db.session.scalars(db.select(Species).order_by(Species.name)).all()
    breeds_list = db.session.scalars(db.select(Breed).order_by(Breed.name)).all()

    return render_template(
        'main/index.html',
        animals=animals,
        species_list=species_list,
        breeds_list=breeds_list,
        selected_species=species_id,
        selected_breed=breed_id,
        only_available=only_available
    )

@bp.route('/animal/<int:id>')
def animal_detail(id):
    animal = db.session.get(Animal, id)
    if animal is None:
        abort(404)
    med_records = db.session.scalars(
        db.select(MedicalRecord).where(MedicalRecord.animal_id == id).order_by(MedicalRecord.visit_date.desc())
    ).all()
    vaccinations = db.session.scalars(
        db.select(Vaccination).where(Vaccination.animal_id == id).order_by(Vaccination.vaccination_date.desc())
    ).all()
    return render_template(
        'main/animal_detail.html',
        animal=animal,
        med_records=med_records,
        vaccinations=vaccinations
    )

@bp.route('/adopt/<int:animal_id>', methods=['POST'])
@login_required
def create_adoption_request(animal_id):
    animal = db.session.get(Animal, animal_id)
    if animal is None:
        abort(404)

    housing = request.form.get('housing_conditions', '').strip()
    experience = request.form.get('experience_notes', '').strip()

    if not housing:
        flash('Укажите жилищные условия для содержания питомца.', 'danger')
        return redirect(url_for('main.animal_detail', id=animal_id))

    if animal.status.name != 'Готов к пристройству':
        flash('Данный питомец в настоящее время недоступен для пристройства.', 'warning')
        return redirect(url_for('main.animal_detail', id=animal_id))

    existing = db.session.scalar(
        db.select(AdoptionRequest).where(
            AdoptionRequest.animal_id == animal_id,
            AdoptionRequest.adopter_id == current_user.id,
            AdoptionRequest.status == 'На рассмотрении'
        )
    )
    if existing:
        flash('Вы уже подали заявку на этого питомца. Ожидайте решения администратора.', 'info')
        return redirect(url_for('main.profile'))

    try:
        req = AdoptionRequest(
            animal_id=animal_id,
            adopter_id=current_user.id,
            housing_conditions=housing,
            experience_notes=experience
        )
        db.session.add(req)
        db.session.commit()
        flash('Заявка на пристройство успешно отправлена!', 'success')
    except (IntegrityError, DBAPIError):
        db.session.rollback()
        flash('Не удалось оформить заявку: проверьте статус животного.', 'danger')

    return redirect(url_for('main.profile'))

@bp.route('/profile')
@login_required
def profile():
    my_requests = db.session.scalars(
        db.select(AdoptionRequest)
        .where(AdoptionRequest.adopter_id == current_user.id)
        .order_by(AdoptionRequest.request_date.desc())
    ).all()
    return render_template('main/profile.html', requests=my_requests)
