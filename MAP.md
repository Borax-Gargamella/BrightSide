# Repository map

Where everything goes. Before creating a file or a folder, find its place here. If it has none, add its row here in the same pull request and list it there.

## Root

| Path | What it is | Who changes it |
|---|---|---|
| `AGENTS.md` | Shared instructions for every AI agent. Single source | PMs |
| `CLAUDE.md` | One line, `@AGENTS.md`, so Claude Code loads the shared instructions | PMs |
| `MAP.md` | This file | Whoever adds a file or folder, in the same pull request |
| `README.md` | Project overview and local set-up | PMs, set-up steps by skeleton owners |
| `LICENSE` | MIT licence (`RNF_LE_1`) | PMs |
| `.gitignore` | Ignored files (build output, `.env`, IDE files) | Anyone, via PR |
| `.env.example` | Names of the environment variables, no values | Anyone, via PR |

## Agents and roles

| Path | What it is |
|---|---|
| `roles/` | Role prompts, tool-neutral. **The only place where a role's text lives.** |
| `.claude/agents/` | Claude Code subagents: frontmatter plus "follow `roles/<name>.md`" |
| `.claude/settings.json` | Claude Code project settings: blocks reading `.env` and `git push` |
| `.github/agents/` | GitHub Copilot custom agents (`<name>.agent.md`): same idea |
| `.github/copilot-instructions.md` | Copilot entry point: points to `AGENTS.md` and repeats the reviewer essentials for Copilot code review |
| `.agents/agents/` | Google Antigravity custom agents: same idea |

How each tool finds the shared instructions:

| Tool | Reads |
|---|---|
| Claude Code | `CLAUDE.md`, which imports `AGENTS.md` |
| GitHub Copilot (VS Code, cloud agent, CLI) | `AGENTS.md` and `.github/copilot-instructions.md` |
| Copilot code review on pull requests | `.github/copilot-instructions.md` |
| Google Antigravity (app, IDE, `agy` CLI) | `AGENTS.md` |

Roles: `micro-plan`, `implementer`, `tester`, `reviewer`, `model-check`. With any tool you can also just say: "Follow `roles/tester.md` for issue #42".

To change a role, edit `roles/<name>.md` only. Wrappers never contain instructions of their own. The one exception is the reviewer section of `.github/copilot-instructions.md`: update it together with `roles/reviewer.md`.

## GitHub

| Path | What it is |
|---|---|
| `.github/ISSUE_TEMPLATE/` | Issue forms: `task.yml`, `bug.yml`. Blank issues are disabled |
| `.github/pull_request_template.md` | Pull request checklist |
| `.github/CODEOWNERS` | Who must approve changes to which paths |
| `.github/workflows/ci.yml` | CI: lint, tests, coverage, build |
| `.vscode/extensions.json` | Recommended VS Code extensions (Ruff, Dart, Flutter, Copilot, PlantUML) |

## Documentation (`docs/`)

| Path | What goes there | Language |
|---|---|---|
| `docs/conventions.md` | Shared names and prototypes: backend folders, names in Python and Dart, REST API, errors, Flutter, allowed libraries, test data | English |
| `docs/spec/requirements.md` | Functional and non-functional requirements (RF, RNF) with ID, priority and text, translated from the RAD | English |
| `docs/spec/use-cases/` | One file per use case, named after its ID: `UC_GR_4.md` | English |
| `docs/spec/models/` | PlantUML diagrams: `class.puml`, one sequence diagram per file `seq_<UC>.puml`, statecharts `sc_<name>.puml`, activity diagrams `ad_<name>.puml` | English |
| `docs/spec/sdd/` | Design: `component.puml`, `deployment.puml`, subsystem interfaces | English |
| `docs/spec/test/` | Category partition and test frames per use case: `cp_<UC>.md` | English |
| `docs/deliverables/` | Final approved documents, PDF only | Italian |
| `docs/proposals/` | Proposed changes to the official documents (RAD, test plan), with their reasons, waiting for the team's approval; once approved they move into the official documents and `docs/spec/` | Italian |

`docs/spec/` must match the official documents. A change to a model goes in the same PR as the code that needs it, listed in the PR with its reason, and the reviewer checks it.

Not in this repository: drafts, Word files, management working documents, personal data of any kind.

## Source code (`src/`)

| Path | What goes there |
|---|---|
| `src/backend/` | Flask REST API (Python). Lint rules in `src/backend/ruff.toml` |
| `src/backend/controllers/` | HTTP endpoints. Parse the request, call a service, return the response. No business logic, no DAO calls |
| `src/backend/services/` | Business logic. One service per area, methods named as in the class diagram |
| `src/backend/services/assistant/kb/` | Knowledge base code of the assistant: validation, cleanup, manifest, Markdown parsing, chunking, indexing |
| `src/backend/dao/` | Database access. One DAO per subsystem (`<code>_dao.py`) and its interface (`<code>_dao_interface.py`), SDD 3.2.2. Owned by the skeleton owner |
| `src/backend/models/` | Entities from the class diagram, one module per entity. Owned by the skeleton owner |
| `src/backend/migrations/` | Alembic migrations (Flask-Migrate), one file per change in `versions/`. Ask before adding one |
| `src/backend/seed.py` | Test data and the `flask --app app seed` command |
| `src/backend/kb_cli.py` | The `flask --app app kb` commands of the assistant's knowledge base (prepare, manifest, build, search) |
| `src/backend/external/` | Clients for third-party services: PVGIS, maps, e-mail, LLM. Each behind an interface so it can be mocked and replaced |
| `src/backend/tests/` | pytest tests, mirroring the package structure |
| `src/backend/tests/integration/` | Integration tests on PostgreSQL (`pytest -m postgres`, `TEST_DATABASE_URL`) |
| `src/app/` | Flutter project: Android app for citizens |
| `src/webapp/` | Flutter Web project: web app for municipalities, installers, regions and admins |
| `src/shared/` | Flutter package `brightside_core`, shared by the app and the web app: API client, session, login pages, theme and logo, map widget (`docs/conventions.md` 5.1) |
| `src/knowledge_base/` | Assistant's knowledge base: source content and indexing scripts |
| `src/knowledge_base/kb/` | Cleaned Markdown documents of the knowledge base and their images (`imgs/`) |
| `src/knowledge_base/kb_sources.yaml`, `kb_scope.yaml`, `kb_manifest.yaml` | Source metadata, cleanup rules and manifest of the knowledge base |

Code shared between app and web app (models, API client, login, map) goes in `src/shared/`.

## Naming

| Item | Pattern | Example |
|---|---|---|
| Branch | `feature/<issue>-<short>` | `feature/42-create-campaign-service` |
| Set-up branch (PMs, no issue) | `setup/<short>` | `setup/agent-conventions` |
| Commit | `#<issue>: <summary>` | `#42: add CampaignService.create` |
| Pull request title | `[<requirement ID>] <short title> – <layer>` | `[RF_GCO_1] create campaign – backend` |
| Test case ID | `TC_<UC>_<k>` | `TC_GR_4_3` |
| pytest test | `test_tc_<uc>_<k>_<short>` | `test_tc_gr_4_3_missing_vat_number` |
| Dart test | `'TC_<UC>_<k> <short>'` | `'TC_GR_4_3 missing VAT number'` |
| pytest test, requirement without test cases | `test_rf_<code>_<n>_<short>` | `test_rf_gu_1_wrong_password_is_rejected` |
| Dart test, requirement without test cases | `'RF_<CODE>_<N> <short>'` | `'RF_GU_1 empty fields are highlighted'` |
