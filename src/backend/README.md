# Backend

Flask REST API in Python. Layers: `controllers → services → dao → models`; `external/` for third-party services.
Lint: `ruff check src/backend` (rules in `ruff.toml`). Tests: `pytest src/backend --cov`.
The project skeleton (`requirements.txt`, app factory, health endpoint, first test) is created in Sprint 0.
