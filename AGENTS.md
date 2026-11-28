# BrightSide · instructions for AI agents

This file is loaded in every session. Keep it short: it points to files, it does not copy them.

## Context

BrightSide helps families plan a rooftop solar system and join municipal group-purchase campaigns.
Clients: an Android app for citizens (Flutter) and a web app for municipalities, installers, regions and admins (Flutter Web).
Both talk only to a Flask REST backend backed by PostgreSQL (Neon, with pgvector for the assistant's knowledge base).

- Specification (English translation of the RAD and SDD): `docs/spec/`. It is the source of truth.
- Where every file goes: `MAP.md`. Check it before creating a file or folder.
- Role prompts (planning, implementing, testing, reviewing): `roles/`.

## Language

- Code, identifiers, comments, commit messages, branch names, issues and pull requests: **English**.
- `docs/spec/` is in English too, translated from the RAD and SDD with the names in `docs/conventions.md` (section 2). Keep requirement and use case IDs exactly as written there (`RF_GCO_1`, `UC_GR_4`).
- User-facing text in the app and web app: Italian.

## Stack and commands

| Part | Lint and format | Tests |
|---|---|---|
| Backend (`src/backend/`) | `ruff check .` and `ruff format --check .` | `pytest --cov` |
| App (`src/app/`) | `flutter analyze` and `dart format --output=none --set-exit-if-changed lib test` | `flutter test --coverage` |
| Web app (`src/webapp/`) | same as the app | `flutter test --coverage` |
| Shared package (`src/shared/`) | same as the app | `flutter test --coverage` |

Run each command from the part's folder. CI runs the same ones (`.github/workflows/ci.yml`).

Local start-up commands are in `README.md` and will be completed when the skeletons exist.

## Architecture

- Backend layers: `controllers → services → dao → models`. Each layer imports only the one below it.
- The SDD names the layers differently. Its `Gestione<Subsystem>Controller` (the RAD control objects, with the application logic) are the classes in `src/backend/services/`, and its `Gestione<Subsystem>DAO` are those in `src/backend/dao/`. "Controllers use the DAOs" in the SDD therefore means services use DAOs. The `src/backend/controllers/` folder holds only the Flask HTTP endpoints, which the SDD does not model: they call services and never a DAO.
- `external/` wraps third-party services (PVGIS, maps, e-mail, LLM). Only services call it.
- Clients never touch the database or third-party APIs directly: they call the REST API.

## Conventions

- Class, attribute and method names come from the class diagram in `docs/spec/models/`.
- Branch: `feature/<issue number>-<short-description>`, e.g. `feature/42-create-campaign-service`.
- Commit: `#<issue number>: <imperative summary>`, e.g. `#42: add CampaignService.create`.
  Lowercase after the colon, no final period, about 72 characters at most.
  One change per commit; stage only the issue's files by name (never `git add .`).
- Pull request: towards `development`, with the template filled in and `Closes #<issue number>`.
  Title `[<requirement ID>] <short title> – <layer>`, e.g. `[RF_GCO_1] create campaign – backend`:
  with Squash and merge it becomes the commit message on `development`.
- Set-up pull requests agreed with the PMs (repository, CI, skeletons) may have no issue and no requirement:
  branch `setup/<short-description>`, commits and title as a plain imperative summary, no `Closes` line.
  For set-up work, wherever this file or `roles/` says "the issue", read "the file list and plan agreed with the PMs".
- Test names carry the test case ID: `test_tc_gr_4_3_<short>` (pytest) or `'TC_GR_4_3 <short>'` (Dart).

## Always

- Work on the issue's branch, only on the files listed in the issue.
- Respect the cross-cutting requirements: `RNF_US_1` (visual feedback for every action), `RNF_US_2`, `RNF_US_3`, `RNF_US_4`, `RNF_AF_5`, `RNF_PE_1`, `RNF_LE_5`. Text in `docs/spec/requirements.md`.
- Run lint and tests before saying you are done.
- When you add a library (`requirements.txt` or `pubspec.yaml`, dev dependencies included), list each one in the pull request under "New dependencies", with what it is for and why an allowed library (`docs/conventions.md` §6) is not enough.
- When you change anything in `docs/` (specification, models, `docs/conventions.md`), list every change and its reason in the pull request, under "Changes outside the code". No PM approves these files: the list is what the reviewer checks.

## Ask first

- Classes or methods that are not in the class diagram.
- Changes to `src/backend/models/`, `src/backend/dao/` or database migrations.
- New dependencies in `requirements.txt` or `pubspec.yaml`.
- Specification documents that contradict each other: stop and report, do not pick one.

## Never

- A Flask controller (`src/backend/controllers/`) that calls a DAO directly.
- Editing an existing test to make it pass, skipping tests, or removing assertions.
- Pushing or opening pull requests. The agent stops at the commit; the human reads the diff, then pushes and opens the pull request.
- Keys, passwords or personal data in code. Use `.env` (never committed); list variable names in `.env.example`.
- Files outside the issue's scope.

## Done means

Lint clean, tests green, every acceptance criterion or test frame of the issue covered, no files outside the plan.
After three failed attempts on the same error, stop and tell the human you are working with.
