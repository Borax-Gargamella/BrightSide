"""Application factory of the BrightSide REST API."""

import importlib
import pkgutil

from flask import Blueprint, Flask
from flask_cors import CORS

import controllers
import models  # noqa: F401  (registers every model on db.metadata for the migrations)
from config import Config
from errors import register_error_handlers
from extensions import db, migrate
from seed import register_seed_command


def create_app(config: type[Config] = Config) -> Flask:
    """Create and configure the Flask application.

    Args:
        config: The configuration class to load, `Config` by default and `TestConfig` in tests.

    Returns:
        The configured application, with extensions initialised and blueprints registered.
    """
    app = Flask(__name__)
    app.config.from_object(config)

    db.init_app(app)
    migrate.init_app(app, db)
    CORS(app, origins=app.config["CORS_ORIGINS"])

    register_error_handlers(app)
    _register_blueprints(app)
    register_seed_command(app)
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
