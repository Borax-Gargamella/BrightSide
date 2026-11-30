# BrightSide

BrightSide helps families plan a rooftop solar system and join group-purchase campaigns run by their municipality.

- **Citizens** use the Android app to enter their home's data, size the system, estimate the payback and join campaigns.
- **Municipalities, installers, regions and admins** use the web app to run campaigns, submit offers and manage accounts.
- An **assistant** answers citizens' questions on energy topics, using a curated knowledge base.

Developed by Team Eos (group C10) for the Software Project Management course, University of Salerno, 2026/27.

## Stack

| Part | Technology |
|---|---|
| Android app | Flutter (Dart) |
| Web app | Flutter Web (Dart) |
| Backend | Flask (Python), REST API |
| Database | PostgreSQL on Neon, pgvector |
| Hosting | Render |
| External services | PVGIS, OpenStreetMap, e-mail API, LLM API |
| CI | GitHub Actions |

## Repository layout

See [`MAP.md`](MAP.md) for what goes where. AI agents start from [`AGENTS.md`](AGENTS.md).

## Local set-up

### Run the backend locally

Requires Python 3.12 (the version used by CI). From the repository root:

```sh
cd src/backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp ../../.env.example .env       # then fill in DATABASE_URL and SECRET_KEY
flask --app app db upgrade       # create or update the tables
flask --app app seed             # optional: empty the database and load the test data
flask --app app run
```

On Windows, if `pip` is not found, use `python -m pip`. `DATABASE_URL` can be the Neon URL (`postgresql://...`, the backend switches it to the psycopg2 driver) or `sqlite:///dev.db` for a quick try.
The test accounts loaded by `seed` are listed in `docs/conventions.md` section 7.

`flask` reads `.env` from the current folder. After changing a model, generate a migration with `flask --app app db migrate -m "<summary>"`, check it by hand and commit it in `migrations/versions/`. Check that the backend is up at <http://127.0.0.1:5000/api/health>: it answers `{"status": "ok", "database": "ok"}`, or `"unreachable"` when the database cannot be reached.

Lint and tests, from `src/backend`:

```sh
ruff check . && ruff format --check .
pytest --cov=.
```

### App and web app

To be completed with the skeletons: Flutter version, `flutter pub get`, run commands.

## Contributing

1. Pick an issue assigned to you and create `feature/<issue>-<short>` from `development`.
2. Plan, code and test following `roles/` and `AGENTS.md`.
3. Open a pull request towards `development` and fill in the template.
4. CI must be green and another team member must approve.

Commits, branches, issues and pull requests are written in English.

## Licence

[MIT](LICENSE)
