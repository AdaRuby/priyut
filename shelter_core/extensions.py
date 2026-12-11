from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase


class BaseModel(DeclarativeBase):
    pass


database = SQLAlchemy(model_class=BaseModel)
schema_migrator = Migrate()
auth_manager = LoginManager()
auth_manager.login_view = 'accounts.signin'
auth_manager.login_message = 'Для перехода в выбранный раздел необходимо войти в учётную запись.'
