"""Health endpoint: tells whether the backend is up and the database reachable."""

from flask import Blueprint, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from extensions import db

health_blueprint = Blueprint("health", __name__, url_prefix="/api")


@health_blueprint.get("/health")
def get_health():
    """Return the status of the backend and of the database.

    Returns:
        Status 200 with `{"status": "ok", "database": "ok" | "unreachable"}`.
    """
    try:
        db.session.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        db.session.rollback()
        database = "unreachable"
    return jsonify({"status": "ok", "database": database})
