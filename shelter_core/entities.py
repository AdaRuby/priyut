from datetime import date, datetime, time
from typing import List, Optional

from flask_login import UserMixin
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from shelter_core.extensions import auth_manager, database


@auth_manager.user_loader
def fetch_authenticated_user(account_id: str):
    return database.session.get(User, int(account_id))


class User(UserMixin, database.Model):
    __tablename__ = 'users'
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'staff', 'volunteer', 'adopter')", name='chk_users_role_valid'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    address: Mapped[Optional[str]] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default='adopter', nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    curated_animals: Mapped[List['Animal']] = relationship(
        foreign_keys='Animal.curator_id', back_populates='curator'
    )
    adoption_requests: Mapped[List['AdoptionRequest']] = relationship(
        foreign_keys='AdoptionRequest.adopter_id', back_populates='adopter'
    )
    schedules: Mapped[List['Schedule']] = relationship(
        back_populates='user', cascade='all, delete-orphan'
    )

    def assign_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def verify_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def has_admin_rights(self) -> bool:
        return self.role == 'admin'

    @property
    def has_medical_rights(self) -> bool:
        return self.role in ('admin', 'staff')

    @property
    def has_shelter_access(self) -> bool:
        return self.role in ('admin', 'staff', 'volunteer')


class Species(database.Model):
    __tablename__ = 'species'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)

    breeds: Mapped[List['Breed']] = relationship(back_populates='species')
    animals: Mapped[List['Animal']] = relationship(back_populates='species')


class Breed(database.Model):
    __tablename__ = 'breeds'
    __table_args__ = (
        UniqueConstraint('name', 'species_id', name='uq_breeds_name_species'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    species_id: Mapped[int] = mapped_column(
        ForeignKey('species.id', ondelete='RESTRICT'), nullable=False
    )

    species: Mapped['Species'] = relationship(back_populates='breeds')
    animals: Mapped[List['Animal']] = relationship(back_populates='breed')


class AnimalStatus(database.Model):
    __tablename__ = 'animal_statuses'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)

    animals: Mapped[List['Animal']] = relationship(back_populates='status')


class Cage(database.Model):
    __tablename__ = 'cages'
    __table_args__ = (
        CheckConstraint('capacity > 0', name='chk_cages_positive_capacity'),
        CheckConstraint(
            'current_occupancy >= 0 AND current_occupancy <= capacity',
            name='chk_cages_occupancy_range',
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    location: Mapped[str] = mapped_column(String(100), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    current_occupancy: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    animals: Mapped[List['Animal']] = relationship(back_populates='cage')


class Animal(database.Model):
    __tablename__ = 'animals'
    __table_args__ = (
        CheckConstraint('age_months >= 0', name='chk_animals_age_valid'),
        CheckConstraint("gender IN ('Самец', 'Самка')", name='chk_animals_gender_valid'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    species_id: Mapped[int] = mapped_column(
        ForeignKey('species.id', ondelete='RESTRICT'), nullable=False
    )
    breed_id: Mapped[int] = mapped_column(
        ForeignKey('breeds.id', ondelete='RESTRICT'), nullable=False
    )
    age_months: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(10), nullable=False)
    color: Mapped[str] = mapped_column(String(64), nullable=False)
    arrival_date: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    status_id: Mapped[int] = mapped_column(
        ForeignKey('animal_statuses.id', ondelete='RESTRICT'), nullable=False
    )
    cage_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey('cages.id', ondelete='SET NULL')
    )
    curator_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey('users.id', ondelete='SET NULL')
    )
    description: Mapped[Optional[str]] = mapped_column(Text)

    species: Mapped['Species'] = relationship(back_populates='animals')
    breed: Mapped['Breed'] = relationship(back_populates='animals')
    status: Mapped['AnimalStatus'] = relationship(back_populates='animals')
    cage: Mapped[Optional['Cage']] = relationship(back_populates='animals')
    curator: Mapped[Optional['User']] = relationship(
        foreign_keys=[curator_id], back_populates='curated_animals'
    )
    medical_records: Mapped[List['MedicalRecord']] = relationship(
        back_populates='animal', cascade='all, delete-orphan'
    )
    vaccinations: Mapped[List['Vaccination']] = relationship(
        back_populates='animal', cascade='all, delete-orphan'
    )
    adoption_requests: Mapped[List['AdoptionRequest']] = relationship(
        back_populates='animal', cascade='all, delete-orphan'
    )


class MedicalRecord(database.Model):
    __tablename__ = 'medical_records'

    id: Mapped[int] = mapped_column(primary_key=True)
    animal_id: Mapped[int] = mapped_column(
        ForeignKey('animals.id', ondelete='CASCADE'), nullable=False
    )
    vet_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey('users.id', ondelete='SET NULL')
    )
    visit_date: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    procedure_type: Mapped[str] = mapped_column(String(64), nullable=False)
    diagnosis: Mapped[Optional[str]] = mapped_column(String(255))
    treatment: Mapped[str] = mapped_column(Text, nullable=False)
    next_visit_date: Mapped[Optional[date]] = mapped_column(Date)

    animal: Mapped['Animal'] = relationship(back_populates='medical_records')
    vet: Mapped[Optional['User']] = relationship()


class Vaccination(database.Model):
    __tablename__ = 'vaccinations'

    id: Mapped[int] = mapped_column(primary_key=True)
    animal_id: Mapped[int] = mapped_column(
        ForeignKey('animals.id', ondelete='CASCADE'), nullable=False
    )
    vet_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey('users.id', ondelete='SET NULL')
    )
    vaccine_name: Mapped[str] = mapped_column(String(100), nullable=False)
    vaccination_date: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    next_due_date: Mapped[Optional[date]] = mapped_column(Date)

    animal: Mapped['Animal'] = relationship(back_populates='vaccinations')
    vet: Mapped[Optional['User']] = relationship()


class AdoptionRequest(database.Model):
    __tablename__ = 'adoption_requests'
    __table_args__ = (
        CheckConstraint(
            "status IN ('На рассмотрении', 'Одобрена', 'Отклонена')",
            name='chk_adoption_requests_status',
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    animal_id: Mapped[int] = mapped_column(
        ForeignKey('animals.id', ondelete='CASCADE'), nullable=False
    )
    adopter_id: Mapped[int] = mapped_column(
        ForeignKey('users.id', ondelete='CASCADE'), nullable=False
    )
    reviewed_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey('users.id', ondelete='SET NULL')
    )
    request_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default='На рассмотрении', nullable=False)
    housing_conditions: Mapped[str] = mapped_column(String(255), nullable=False)
    experience_notes: Mapped[Optional[str]] = mapped_column(Text)
    decision_comment: Mapped[Optional[str]] = mapped_column(Text)
    decision_date: Mapped[Optional[datetime]] = mapped_column(DateTime)

    animal: Mapped['Animal'] = relationship(back_populates='adoption_requests')
    adopter: Mapped['User'] = relationship(
        foreign_keys=[adopter_id], back_populates='adoption_requests'
    )
    reviewer: Mapped[Optional['User']] = relationship(foreign_keys=[reviewed_by_id])


class Schedule(database.Model):
    __tablename__ = 'schedules'

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey('users.id', ondelete='CASCADE'), nullable=False
    )
    shift_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    task_description: Mapped[str] = mapped_column(String(255), nullable=False)

    user: Mapped['User'] = relationship(back_populates='schedules')
