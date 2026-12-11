from flask import Flask

from shelter_core.blueprints.accounts import accounts_bp
from shelter_core.blueprints.catalog import catalog_bp
from shelter_core.blueprints.management import management_bp
from shelter_core.extensions import auth_manager, database, schema_migrator
from shelter_core.settings import AppSettings


def build_application(settings_obj=AppSettings) -> Flask:
    web_app = Flask(__name__, template_folder='views')
    web_app.config.from_object(settings_obj)

    database.init_app(web_app)
    schema_migrator.init_app(web_app, database)
    auth_manager.init_app(web_app)

    web_app.register_blueprint(catalog_bp)
    web_app.register_blueprint(accounts_bp, url_prefix='/auth')
    web_app.register_blueprint(management_bp, url_prefix='/admin')

    return web_app
