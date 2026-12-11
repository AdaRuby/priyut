import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / '.env')


class AppSettings:
    SECRET_KEY = os.getenv('SECRET_KEY', 'shelter-ais-secure-token-2026')
    SQLALCHEMY_DATABASE_URI = os.getenv(
        'DATABASE_URL',
        'postgresql+psycopg2://postgres:Ilovegirls@localhost:5000/animal_shelter_db',
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
