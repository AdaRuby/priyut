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

application = build_application()


@application.shell_context_processor
def register_shell_objects():
    return {
        'db': database,
        'Species': Species,
        'Breed': Breed,
        'AnimalStatus': AnimalStatus,
        'Cage': Cage,
        'User': User,
        'Animal': Animal,
        'MedicalRecord': MedicalRecord,
        'Vaccination': Vaccination,
        'AdoptionRequest': AdoptionRequest,
        'Schedule': Schedule,
    }


if __name__ == '__main__':
    application.run(host='0.0.0.0', port=5001, debug=True)
