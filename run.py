from app import create_app, db
from app.models import Species, Breed, AnimalStatus, Cage, User, Animal, MedicalRecord, Vaccination, AdoptionRequest, Schedule

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'Species': Species,
        'Breed': Breed,
        'AnimalStatus': AnimalStatus,
        'Cage': Cage,
        'User': User,
        'Animal': Animal,
        'MedicalRecord': MedicalRecord,
        'Vaccination': Vaccination,
        'AdoptionRequest': AdoptionRequest,
        'Schedule': Schedule
    }

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)
