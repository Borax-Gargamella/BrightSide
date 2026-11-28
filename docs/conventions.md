# BrightSide · conventions

This file is cited by every issue. It fixes the names and prototypes that more than one person needs, so nobody has to wait for someone else's code to learn what a class is called.

Sources: the RAD, the SDD and the repository files (`AGENTS.md`, `MAP.md`, `CODEOWNERS`, `ci.yml`, `ruff.toml`, `.env.example`). Each rule names its source. Nothing here is invented: where information is still missing, the file says `TODO` and who must decide. Fill each TODO when it is decided, and keep this file up to date.

**Who decides.** The team members decide this file. Every change goes through a pull request that lists it, with its reason, under "Changes outside the code" (`AGENTS.md`), and the reviewer checks it.

**Language.** Everything is in English, including code, names, comments and documentation. The only exception is the text the user sees in the app and the web app (messages, labels, buttons), which is in Italian. The RAD and the SDD are being translated into English, and the names below are the English names the translation must use.

Requirement, use case and test IDs stay exactly as in the documents (`RF_GCO_1`, `UC_GR_4`, `TC_GR_4_3`), as `AGENTS.md` requires.

> TODO (team members): confirm that the translation keeps the IDs unchanged, including the subsystem abbreviations (GU, GA, GCI, GCO, GR, GI, GAI).

---

## 1. Backend folders

Layers: `controllers → services → dao → models`. Each layer imports only the layer below it. `external/` sits outside the layers, and only services call it (`AGENTS.md`, SDD 3.2.2).

| Folder | What goes there | SDD component |
|---|---|---|
| `src/backend/controllers/` | **REST endpoints** (Flask): parse and validate the request, call one service, return the response. No business logic, no DAO calls | not modelled in the SDD |
| `src/backend/services/` | **`<Name>Controller`** components with the RAD **control** objects: application logic, validation, coordination of external services | `<Name>Controller` |
| `src/backend/dao/` | **DAOs and their interfaces**. The interfaces form the Persistence Interface subsystem; DAOs plus the database form Persistence | `<Name>DAO` |
| `src/backend/models/` | **Entity models** from the RAD class diagram | — |
| `src/backend/external/` | **External service connectors**, each behind an interface so that it can be mocked and replaced (`RNF_IN_4`) | External Services Integration |
| `src/backend/tests/` | pytest, mirroring the package structure | — |

`dao/` and `models/` belong to the skeleton owner: ask before changing them (`AGENTS.md`).

Skeleton files at the root of `src/backend/` (issue #4): `app.py` (`create_app(config)`, the application factory), `config.py` (`Config`, `TestConfig`), `extensions.py` (`db`, `migrate`), `errors.py` (section 4). `create_app` registers every Flask `Blueprint` defined at module level in a module of `controllers/`, so a new endpoint module needs no other wiring. Endpoint modules are named `<area>_api.py` (`controllers/health_api.py`).

### 1.1 Subsystems and their components (SDD 3.2, 3.2.2)

| ID | Subsystem | Name in code | Controller → `services/` | DAO | GUI |
|---|---|---|---|---|---|
| GU | User Management | `user` | `UserController` → `services/user/` | `UserDAO` | `UserGUI` |
| GA | Admin Management | `admin` | `AdminController` → `services/admin/` | `AdminDAO` | `AdminGUI` |
| GCI | Citizen Management | `citizen` | `CitizenController` → `services/citizen/` | `CitizenDAO` | `CitizenGUI` |
| GCO | Municipality Management | `municipality` | `MunicipalityController` → `services/municipality/` | `MunicipalityDAO` | `MunicipalityGUI` |
| GR | Region Management | `region` | `RegionController` → `services/region/` | `RegionDAO` | `RegionGUI` |
| GI | Installer Management | `installer` | `InstallerController` → `services/installer/` | `InstallerDAO` | `InstallerGUI` |
| GAI | AI Assistant Management | `assistant` | `AssistantController` → `services/assistant/` | `AssistantDAO` | `AssistantGUI` |
| ISE | External Services Integration | `external` | — | — | — |
| PINT | Persistence Interface | DAO interfaces | — | — | — |
| PST | Persistence | DAOs + database | — | — | — |

Each SDD controller component is one package in `services/`. Each RAD control object is one class in that package, in its own module (2.3).

What each DAO holds (SDD 3.2.2):

| DAO | Entities |
|---|---|
| `UserDAO` | `Credentials` |
| `AdminDAO` | `Region` |
| `CitizenDAO` | `Citizen`, `Property`, `EnergySheet`, `Enrollment` |
| `MunicipalityDAO` | `Campaign`, `Lot`, `Package` |
| `RegionDAO` | `Municipality`, `Installer` |
| `InstallerDAO` | `Offer` |
| `AssistantDAO` | `Conversation`, `Question`, `KnowledgeBaseContent`, `Answer`, `OfficeContact`, `StaticFaq`, and the pgvector knowledge base |

- An entity used by several subsystems stays in the DAO of the subsystem that creates and modifies it. The other subsystems reach it through that subsystem's interface (SDD 3.2.2).
- In code, a sequence-diagram call on an entity (`Campaign.save(...)`) is a DAO call, because services reach data only through DAO interfaces (SDD 3.2.2).
- The RAD models objects for six use cases only (UC_GI_1, UC_GCI_15, UC_GCO_1, UC_GR_4, UC_AI_1, UC_GI_2). Any other control class needs approval before it is created (`AGENTS.md`).

Decided (issue #5): one DAO per subsystem, as in the SDD. Each subsystem has `dao/<code>_dao_interface.py` with the abstract class `<Name>DAOInterface` (Persistence Interface) and `dao/<code>_dao.py` with `<Name>DAO(<Name>DAOInterface)` (Persistence), for example `dao/municipality_dao.py` with `MunicipalityDAO`. A DAO holds the SQLAlchemy session (`db.session` by default). The interfaces start empty: each feature issue adds its methods. Writes go inside `with transaction():` (`dao/base.py`), which commits, rolls back on error and raises `DataPersistenceError` for database errors.

### 1.2 External service connectors (`external/`)

| Service | Connector | Notes |
|---|---|---|
| Map service (OpenStreetMap) | `MapServiceClient` | the backend does the geocoding, at most one request per second, and saves the coordinates after the first search; the clients only download tiles (SDD 3.3) |
| LLM (Gemini) | `LlmClient` | no data that identifies the citizen (`RNF_LE_5`); static FAQ fallback after 10 s (`RNF_AF_7`) |
| PVGIS | `PvgisClient` | backend only: PVGIS does not accept calls from a browser (SDD 3.3) |
| E-mail API | `EmailClient` | notifications only; credentials are sent by PEC (SDD 3.3) |

> TODO (team members): the RAD defines `MapServiceClient` and `LlmClient` (as boundary objects), but nothing for PVGIS and e-mail: confirm `PvgisClient` and `EmailClient`. Choose Brevo or Mailjet. Decide how an interface and its implementation are named (for example `LlmClient` and `GeminiLlmClient`).

Keys come from `.env` and are listed in `.env.example`: `DATABASE_URL`, `SECRET_KEY`, `LLM_API_KEY`, `EMAIL_API_KEY`. `CORS_ORIGINS` lists the allowed origins, comma-separated; empty or `*` allows every origin and is for development only.

---

## 2. Names

Names come from the RAD class diagram and sequence diagrams (`AGENTS.md`, SDD 3.2.2), and from `docs/spec/models/class.puml` once it exists. If a name you need is missing, add it here in the same pull request, before you use it, and list it in the pull request.

> The names in this section are the proposed English names for the RAD translation. They become fixed when the pull request that adds them is approved.

### 2.1 How to write them

| Item | Python (ruff `N`) | Dart (`flutter analyze`) |
|---|---|---|
| Class, enum | `PascalCase`: `CampaignCreationService` | `PascalCase`: `CampaignCreationService` |
| Method, function, attribute, variable | `snake_case`: `validate_campaign_data(campaign_data)` | `lowerCamelCase`: `validateCampaignData(campaignData)` |
| Enum member | `UPPER_CASE`: `CampaignStatus.OPEN` | `lowerCamelCase`: `CampaignStatus.open` |
| Constant | `UPPER_CASE` | `lowerCamelCase` |
| Acronym | one word: `vat_number`, `total_power_kwp`, `LlmClient` | `vatNumber`, `totalPowerKwp`, `LlmClient` |
| File | `campaign_creation_service.py` | `campaign_creation_form_view.dart` |
| Test | `test_tc_<uc>_<k>_<short>` (`MAP.md`) | `'TC_<UC>_<k> <short>'` (`MAP.md`) |

The tables below use the Python spelling. Dart uses the same words in `lowerCamelCase` (`opening_date` → `openingDate`).

### 2.2 Entities and attributes (RAD 3.4.3.4)

Every entity has the primary key `id`. Foreign keys are named `<entity>_id` (`campaign_id`). Models are in `src/backend/models/`, one module per entity (issue #5).

| Entity | Attributes (type) |
|---|---|
| `Credentials` | `username` (str, unique), `password_hash` (str, salted hash only), `role` (Role), `active` (bool, default true) |
| `Installer` | `company_name`, `vat_number` (unique), `certified_email`, `contact_person`, `operating_area` (str) |
| `Region` | `name`, `email` (str) |
| `Municipality` | `name`, `province`, `email` (str) |
| `Citizen` | `first_name`, `last_name`, `email` (str, unique); `isee_band` (IseeBand, optional) |
| `Property` | `address`, `roof_type`, `roof_orientation` (str); `available_area`, `contracted_power`, `annual_consumption`, `latitude`, `longitude` (float). Everything but `address` is optional until the citizen fills it in |
| `EnergySheet` | `generation_date` (date); `system_size` (float); `battery_benefit`, `incentives`, `rec_zone` (str) |
| `Campaign` | `name` (str); `opening_date`, `closing_date` (date); `min_enrollments` (int); `status` (CampaignStatus) |
| `Package` | `name`, `description` (str) |
| `Lot` | `name` (str); `member_count` (int); `total_power_kwp`, `latitude`, `longitude` (float); `status` (LotStatus); `offers_closing_date` (date) |
| `Offer` | `price_per_kwp` (float); `warranty_years`, `installation_days` (int); `status` (OfferStatus) |
| `Enrollment` | `enrollment_date` (date); `status` (EnrollmentStatus) |
| `OfficeContact` | `office`, `email`, `phone` (str) |
| `Conversation` | `screen`, `source_field` (str); `started_at` (datetime) |
| `Question` | `text` (str, max 1000); `validation_result` (str); `category` (QuestionCategory) |
| `Answer` | `text`, `cited_sources`, `suggested_section` (str) |
| `KnowledgeBaseContent` | `title`, `topic`, `text` (str) |
| `StaticFaq` | `question`, `answer` (str) |

`KnowledgeBaseContent` also has `embedding`: a pgvector `vector(768)` on PostgreSQL and a JSON list on SQLite (`models/types.py`, `VectorEmbedding`).

Associations (issue #5). The RAD has no class diagram yet, so they come from the entity descriptions (RAD 3.4.3.1) and the scenarios:

| Association | In the database |
|---|---|
| `Credentials` 1–1 `Region`, `Municipality`, `Installer`, `Citizen` | `credentials_id` (unique) on each profile. The admin has credentials only |
| `Region` registers and manages `Municipality`; `Region` registers `Installer` | `municipality.region_id`, `installer.region_id` |
| `Municipality` groups `Citizen` | `citizen.municipality_id` |
| `Citizen` owns `Property`; an `EnergySheet` belongs to a `Property` and a `Citizen` | `property.citizen_id`, `energy_sheet.property_id`, `energy_sheet.citizen_id` |
| `Municipality` publishes `Campaign`; `Campaign` contains `Lot` | `campaign.municipality_id`, `lot.campaign_id` |
| `Campaign` admits `Package`; `Lot` requires `Package` | tables `campaign_package`, `lot_package` |
| `Installer` submits `Offer` for a `Lot` | `offer.installer_id`, `offer.lot_id`, one offer per installer and lot |
| `Citizen` joins `Campaign` with a `Package` and an `EnergySheet` | `enrollment.citizen_id`, `campaign_id`, `package_id`, `energy_sheet_id` (optional), `lot_id` (optional, set when lots are formed) |
| `Conversation` contains `Question`; `Question` has one `Answer`; `Answer` cites `KnowledgeBaseContent` | `question.conversation_id`, `answer.question_id` (unique), table `answer_content` |

> TODO (team members): confirm the associations above when `docs/spec/models/class.puml` is added, and whether `Conversation` must be linked to the citizen (`RNF_LE_5`).

Enum members are in English. The label the user sees is in Italian.

| Enum | Members → label shown to the user |
|---|---|
| `CampaignStatus` | `SCHEDULED` "Programmata", `OPEN` "Aperta", `CANCELLED` "Annullata", `CLOSED` "Chiusa" (statechart of `Campaign`) |
| `Role` | `CITIZEN` "Cittadino", `MUNICIPALITY` "Comune", `INSTALLER` "Installatore", `REGION` "Regione", `ADMIN` "Amministratore" (SDD 3.2.2) |
| `IseeBand` | `LOW` "fino a 9.530 €", `LOWER_MIDDLE` "da 9.530 a 20.000 €", `UPPER_MIDDLE` "da 20.000 a 40.000 €", `HIGH` "oltre 40.000 €