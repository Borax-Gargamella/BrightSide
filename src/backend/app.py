"""Application factory of the BrightSide REST API."""

import importlib
import pkgutil

from flask import Blueprint, Flask
from flask_cors import CORS

import controllers
import models  # noqa: F401  (registers every model on db.metadata for the migrations)
from assistant_cli import register_assistant_commands
from config import Config
from controllers.auth import SERVICE_KEY
from dao.user_dao import UserDAO
from errors import register_error_handlers
from extensions import db, migrate
from kb_cli import register_kb_commands
from seed import register_seed_command
from services.user.authentication_service import AuthenticationService


def create_app(config: type[Config] = Config) -> Flask:
    """Create and configure the Flask application.

    Args:
        config: The configuration class to load, `Config` by default and `TestConfig` in tests.

    Returns:
        The configured application, with extensions initialised and blueprints registered.

    Raises:
        ValueError: `SECRET_KEY` is not set, so the access tokens cannot be signed.
    """
    app = Flask(__name__)
    app.config.from_object(config)

    db.init_app(app)
    migrate.init_app(app, db)
    CORS(app, origins=app.config["CORS_ORIGINS"])
    # One service per application: it owns the deny list of the logged-out tokens.
    app.extensions[SERVICE_KEY] = AuthenticationService(UserDAO(), app.config["SECRET_KEY"])

    register_error_handlers(app)
    _register_blueprints(app)
    register_seed_command(app)
    register_kb_commands(app)
    register_assistant_commands(app)
    return app


def _register_blueprints(app: Flask) -> None:
    """Register every blueprint defined at module level in the `controllers` package.

    Args:
        app: The application to register the blueprints on.
    """
    for module_info in pkgutil.walk_packages(controllers.__path__, prefix="controllers."):
        module = importlib.import_module(module_info.name)
        for attribute in vars(module).values():
            if isinstance(attribute, Blueprint) and attribute.name not in app.blueprints:
                app.register_blueprint(attribute)
