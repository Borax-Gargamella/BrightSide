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

To be completed with the skeletons.

- Backend: Python version, virtual environment, `pip install -r requirements.txt`, `.env` from `.env.example`, start command.
- App and web app: Flutter version, `flutter pub get`, run commands.

## Contributing

1. Pick an issue assigned to you and create `feature/<issue>-<short>` from `development`.
2. Plan, code and test following `roles/` and `AGENTS.md`.
3. Open a pull request towards `development` and fill in the template.
4. CI must be green and another team member must approve.

Commits, branches, issues and pull requests are written in English.

## Licence

[MIT](LICENSE)
