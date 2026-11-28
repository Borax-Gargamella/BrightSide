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

> TODO (team members): `MAP.md` says "one DAO per entity", but the SDD has one DAO per subsystem. Choose between `dao/municipality_dao.py` with `MunicipalityDao` (SDD) and `dao/campaign_dao.py` with `CampaignDao` (`MAP.md`), and decide how an interface and its PostgreSQL implementation are named.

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

Every entity has the primary key `id`. Foreign keys are named `<entity>_id` (`campaign_id`).

| Entity | Attributes (type) |
|---|---|
| `Credentials` | `username` (str), `password_hash` (str, salted hash only) |
| `Installer` | `company_name`, `vat_number`, `certified_email`, `contact_person`, `operating_area` (str) |
| `Region` | `name`, `email` (str) |
| `Municipality` | `name`, `province`, `email` (str) |
| `Citizen` | `first_name`, `last_name`, `email`, `isee_band` (str) |
| `Property` | `address`, `roof_type`, `roof_orientation` (str); `available_area`, `contracted_power`, `annual_consumption` (float) |
| `EnergySheet` | `generation_date` (date); `system_size` (float); `battery_benefit`, `incentives`, `rec_zone` (str) |
| `Campaign` | `name` (str); `opening_date`, `closing_date` (date); `min_enrollments` (int); `status` (CampaignStatus) |
| `Package` | `name`, `description` (str) |
| `Lot` | `member_count` (int); `total_power_kwp`, `latitude`, `longitude` (float) |
| `Offer` | `price_per_kwp` (float); `warranty_years`, `installation_days` (int); `status` (OfferStatus) |
| `Enrollment` | `enrollment_date` (date); `status` (EnrollmentStatus) |
| `OfficeContact` | `office`, `email`, `phone` (str) |
| `Conversation` | `screen`, `source_field` (str); `started_at` (datetime) |
| `Question` | `text` (str, max 1000); `validation_result` (str); `category` (QuestionCategory) |
| `Answer` | `text`, `cited_sources`, `suggested_section` (str) |
| `KnowledgeBaseContent` | `title`, `topic`, `text` (str) |
| `StaticFaq` | `question`, `answer` (str) |

Enum members are in English. The label the user sees is in Italian.

| Enum | Members → label shown to the user |
|---|---|
| `CampaignStatus` | `SCHEDULED` "Programmata", `OPEN` "Aperta", `CANCELLED` "Annullata", `CLOSED` "Chiusa" (statechart of `Campaign`) |
| `OfferStatus` | `SUBMITTED` "Presentata" (UC_GI_2); TODO (team members): other values |
| `EnrollmentStatus` | TODO (team members): values |
| `QuestionCategory` | `IN_SCOPE`, `OUT_OF_SCOPE`, `PERSONAL_ESTIMATE` (entity `Question`) |

> TODO (team members), RAD inconsistencies to fix before the models are written: `Credentials` has no role, yet the backend checks the role; `Offer` has a single `price_per_kwp`, while UC_GI_2 asks for one price per package; there is no admin entity.

### 2.3 Control objects → classes in `services/` (RAD 3.4.3.3)

| Class | Module | Role |
|---|---|---|
| `CredentialsManager` | `services/user/credentials_manager.py` | generates credentials and hashes passwords with a salt, for admin, region and citizen flows |
| `EnergySheetGenerationService` | `services/citizen/energy_sheet_generation_service.py` | UC_GCI_15 |
| `CampaignCreationService` | `services/municipality/campaign_creation_service.py` | UC_GCO_1 |
| `CampaignValidator` | `services/municipality/campaign_validator.py` | UC_GCO_1 |
| `InstallerRegistrationService` | `services/region/installer_registration_service.py` | UC_GR_4 |
| `InstallerDataValidator` | `services/region/installer_data_validator.py` | UC_GR_4: required fields, PEC format, duplicate VAT number |
| `CampaignLotViewService` | `services/installer/campaign_lot_view_service.py` | UC_GI_1 |
| `OfferSubmissionService` | `services/installer/offer_submission_service.py` | UC_GI_2 |
| `OfferValidator` | `services/installer/offer_validator.py` | UC_GI_2 |
| `AssistantSupportService` | `services/assistant/assistant_support_service.py` | UC_AI_1 |
| `QuestionValidator` | `services/assistant/question_validator.py` | UC_AI_1 |
| `QuestionClassifier` | `services/assistant/question_classifier.py` | UC_AI_1 |
| `ContentRetriever` | `services/assistant/content_retriever.py` | UC_AI_1 |
| `AnswerGenerator` | `services/assistant/answer_generator.py` | UC_AI_1 |

Suffixes: a `Service` coordinates a use case; a `Validator`, `Classifier`, `Retriever`, `Generator` or `Manager` does one task for a service.

### 2.4 Boundary objects → Flutter views (RAD 3.4.3.2)

| View | Client · subsystem | Use case |
|---|---|---|
| `MyPropertiesView` | app · citizen | UC_GCI_15 |
| `EnergySheetGenerationView` | app · citizen | UC_GCI_15 |
| `AssistantAccessButton` | app · assistant; on every screen and as a help icon next to form fields | UC_AI_1 |
| `AssistantConversationView` | app · assistant | UC_AI_1 |
| `StaticFaqView` | app · assistant | UC_AI_1 |
| `MunicipalityDashboardView` | webapp · municipality | UC_GCO_1 |
| `CampaignCreationFormView` | webapp · municipality | UC_GCO_1 |
| `InstallerManagementView` | webapp · region | UC_GR_4 |
| `InstallerRegistrationFormView` | webapp · region | UC_GR_4 |
| `RegistrationOutcomeView` | webapp · region | UC_GR_4 |
| `InstallerCampaignsView` | webapp · installer | UC_GI_1 |
| `LotDetailsView` | webapp · installer | UC_GI_1 |
| `OfferSubmissionFormView` | webapp · installer | UC_GI_2 |
| `OfferSummaryView` | webapp · installer | UC_GI_2 |

### 2.5 Methods from the sequence diagrams (RAD 3.4.4.1)

Services and DAOs are Python (snake_case); views are Dart (lowerCamelCase).

**SD_GCO_1, Campaign Creation**

| Owner | Method |
|---|---|
| `MunicipalityDashboardView` | `selectNewCampaign()`, `showConfirmation()` |
| `CampaignCreationService` | `start_campaign_creation()`, `create_campaign(campaign_data)`, `determine_initial_status(opening_date)` |
| `CampaignValidator` | `validate_campaign_data(campaign_data)`: required fields filled in, `min_enrollments > 0`, `opening_date >= today`, `closing_date >= opening_date` |
| `CampaignCreationFormView` | `showForm(packages)`, `enterDataAndConfirm(name, openingDate, closingDate, minEnrollments, packages)`, `highlightDatesAndShowWarning()`, `highlightFieldsAndShowError()`, `showSystemError(message)`, `showMessage(message)`, `selectCancel()`, `closeFormAndReturnToDashboard()` |
| municipality DAO | `get_available_packages()`, `save_campaign(campaign_data, status, municipality)` |
| region DAO | `get_authenticated_municipality()` |

**SD_GCI_15, Energy Sheet Generation**

| Owner | Method |
|---|---|
| `MyPropertiesView` | `selectProperty(propertyId)`, `showIncompleteDataWarning()`, `redirectToUserArea()` |
| `EnergySheetGenerationService` | `start_sheet_generation(property_id)`, `generate_energy_sheet(property_data)`, `check_data_completeness(property_data)` (address, roof type and orientation, available area, contracted power, annual consumption), `cancel_generation()` |
| `EnergySheetGenerationView` | `showDataSummary(propertyData)`, `confirmGeneration()`, `showError(message)`, `showMessage(message)`, `showConfirmation()`, `selectCancel()` |
| citizen DAO | `get_property_data(property_id)`, `get_authenticated_citizen()`, `save_energy_sheet(property_data, property, citizen)` |

**SD_AI_1, AI Assistant Support Request**

| Owner | Method |
|---|---|
| `AssistantAccessButton` | `openAssistant(screen, field)` |
| `AssistantSupportService` | `start_conversation(screen, field)`, `handle_question(text)`, `close_conversation()` |
| `QuestionValidator` | `validate(question)` |
| `QuestionClassifier` | `classify(question, screen, field)` |
| `ContentRetriever` | `retrieve(question, screen, field)` |
| `AnswerGenerator` | `generate(question, contents)`, `check_groundedness(generated_text, contents)` |
| `LlmClient` | `complete(question, contents)` |
| `AssistantConversationView` | `showAiNotice()`, `send(text)`, `showInvalidQuestionWarning(result)`, `showOutOfScope(contacts)`, `showEnergySheetReferral()`, `showAnswer(answer)`, `showInformationUnavailable(contacts)`, `close()` |
| `StaticFaqView` | `showFaqs(faqs)` |
| assistant DAO | `add_to_conversation(conversation, item)`, `get_office_contacts()`, `search_contents(question, screen, field)`, `list_static_faqs()` |

Error outcomes in the sequence diagrams become Python exceptions: `InconsistentDatesError`, `InvalidDataError`, `DatabaseConnectionError`, `DataPersistenceError`, `UngroundedAnswerError`.

> TODO (team members): method names for UC_GI_1, UC_GR_4 and UC_GI_2. These use cases have no sequence diagram.

---

## 3. REST API

Fixed (SDD 3.1, 3.2.2, 3.3):
- One REST API serves both the app and the web app, over HTTPS only.
- The client sends its access token with every request. The backend checks the token and the role (citizen, municipality, installer, region, admin) and keeps no sessions.
- The token is signed with `SECRET_KEY` (`.env.example`).
- Every response arrives within 30 s (`RNF_PE_1`). The assistant answers within 10 s in 90% of cases (`RNF_PE_4`).
- Paths and JSON keys are in English.

### 3.1 Prefix per subsystem

> TODO (team members): one prefix per subsystem, for example from the names in 1.1 (`/user`, `/admin`, `/citizen`, `/municipality`, `/region`, `/installer`, `/assistant`), and a version segment if any (`/api/v1`).

### 3.2 JSON format

> TODO (team members): key style (`snake_case` as in Python or `camelCase` as in Dart) and the shape of success responses.

### 3.3 Dates

> TODO (team members): the format of dates and date-times, and the time zone.

### 3.4 Access token

Fixed (issue #6): the client sends the token in the header `Authorization: Bearer <token>`. `ApiClient` in `brightside_core` (5.1) adds it to every request once `token` is set, and `Session` keeps the token and the role on the device.

> TODO (team members): token type (JWT?), lifetime, and what logout (`RF_GU_4`) does with the token on the backend.

---

## 4. Errors

Fixed: every failure is shown to the user with an error message (`RNF_AF_3`, `RNF_US_1`). Messages are in Italian because the user reads them (`AGENTS.md`). Error codes and JSON keys are in English.

### 4.1 JSON format

Fixed (issue #4). Every error response has this body, whatever the HTTP code:

```json
{"error": {"code": "INVALID_DATA", "message": "Dati non validi, controllare i campi evidenziati", "fields": ["name", "opening_date"]}}
```

- `code`: an English `UPPER_CASE` code, stable, that the clients can test.
- `message`: the Italian text shown to the user.
- `fields`: the names of the invalid request fields (JSON keys), so that the forms can highlight them (UC_GCO_1, UC_GR_4, UC_GI_2). An empty list when the error is not about fields.

Services raise a subclass of `BrightSideError` (`errors.py`), which has `status`, `code`, `message` and `fields`. The message and the fields can be passed when raising; otherwise the defaults below apply. `register_error_handlers(app)` turns each exception into the body above.

| Exception | HTTP | `code` | Default message |
|---|---|---|---|
| `InvalidDataError` | 400 | `INVALID_DATA` | "Dati non validi, controllare i campi evidenziati" |
| `InconsistentDatesError` | 400 | `INCONSISTENT_DATES` | "Le date inserite non sono coerenti" |
| `DataPersistenceError` | 500 | `DATA_PERSISTENCE_ERROR` | "Errore di sistema, riprovare più tardi" |
| `UngroundedAnswerError` | 502 | `UNGROUNDED_ANSWER` | "Informazione non disponibile, contattare gli uffici competenti" |
| `DatabaseConnectionError` | 503 | `DATABASE_CONNECTION_ERROR` | "Impossibile connettersi al database, riprovare più tardi" |
| HTTP error from Flask (unknown URL, wrong method, ...) | its own | `NOT_FOUND`, `METHOD_NOT_ALLOWED`, ... (Werkzeug name in `UPPER_CASE`) | Italian text per code, in `errors.py` |
| any other exception | 500 | `INTERNAL_ERROR` | "Errore di sistema, riprovare più tardi"; logged with the stack trace, which never reaches the response |

The exceptions are the error outcomes of the sequence diagrams (2.5). A use case passes its own message when the RAD gives one (4.2).

On the clients, `ApiClient` (5.1) turns every error body into `ApiException(code, message, fields)`. Two codes come from the client itself, not from the backend:

| Case | `code` | Message |
|---|---|---|
| No response from the server (no connection, or no answer within 30 s, `RNF_PE_1`) | `NETWORK_ERROR` | "Impossibile contattare il server, riprovare più tardi" |
| Error response without a valid error body | `INTERNAL_ERROR` | "Errore di sistema, riprovare più tardi" |

> TODO (team members): confirm the default messages of `InvalidDataError`, `InconsistentDatesError` and `UngroundedAnswerError` (the RAD gives no wording), and the exceptions still needed for 401, 403, 404 and 409 (login, roles, duplicate VAT number, offer already submitted).

### 4.2 HTTP codes and messages from the use cases (RAD 3.4.2)

Text in quotes is the exact wording in the RAD. "TODO wording" means the RAD describes the message but gives no text.

| Use case · flow | Case | HTTP | Message (Italian) |
|---|---|---|---|
| UC_GI_1 · 1.a2 | Geographic filter invalid or outside the operating area | TODO | TODO wording (a warning that asks to change or remove the filter) |
| UC_GI_1 · 2.a1 | No active campaign | TODO | TODO wording |
| UC_GI_1 · 4.a1 | Campaign without lots | TODO | TODO wording |
| UC_GI_1 · 2.b1 | Database error | TODO | "Impossibile connettersi al database, riprovare più tardi" |
| UC_GI_1 · 4.b1 | Map service error | TODO | "Impossibile connettersi al Servizio Mappe, riprovare più tardi" |
| UC_GCI_15 · 2.a1 | Incomplete property data | TODO | TODO wording (lists the missing data) |
| UC_GCI_15 · 4.b1 | Persistence error | TODO | "Errore di sistema, riprovare più tardi" (SD_GCI_15) |
| UC_GCO_1 · 4.a2 | Inconsistent dates | TODO | TODO wording |
| UC_GCO_1 · 4.b2 | Missing fields, or minimum enrollments ≤ 0 | TODO | TODO wording |
| UC_GCO_1 · 5.a2 | Database error | TODO | TODO (team members): choose "Impossibile salvare la campagna a causa di un errore di sistema. Riprovare più tardi" (use case) or "Impossibile salvare la campagna. Riprovare più tardi" (sequence diagram) |
| UC_GR_4 · 4.a2 | VAT number already registered | TODO | "Attenzione: Partita IVA già registrata nel sistema" |
| UC_GR_4 · 4.b2 | Missing fields or invalid format (PEC without "@") | TODO | TODO wording |
| UC_GR_4 · 4.c1 | Database error | TODO | "Impossibile connettersi al database, riprovare più tardi" |
| UC_AI_1 · 4.a1 | Invalid question (empty, over 1,000 characters, offensive, or trying to change the assistant's behaviour) | TODO | TODO wording |
| UC_AI_1 · 4.b1 | Out of scope | TODO | TODO wording (lists the topics covered) |
| UC_AI_1 · 4.c1 | No relevant content | TODO | TODO wording (with office contacts) |
| UC_AI_1 · 4.d1 | LLM unavailable or no answer after 10 s | TODO | TODO wording (followed by the static FAQ) |
| UC_GI_2 · 2.a1 | Offer already submitted | TODO | "Hai già presentato un'offerta per questo lotto. Puoi modificarla o ritirarla fino alla chiusura" |
| UC_GI_2 · 4.a2 | Fields empty, not numeric, or ≤ 0 | TODO | TODO wording |
| UC_GI_2 · 2.b1, 4.b1 | Offer deadline passed | TODO | "Il termine per la presentazione delle offerte è scaduto" |
| UC_GI_2 · 7.a1 | Save error | TODO | "Impossibile salvare l'offerta, riprovare più tardi" |

Success messages: "Campagna creata con successo" (UC_GCO_1), "Scheda energetica salvata con successo" (UC_GCI_15), "Azienda registrata con successo" (UC_GR_4), "Offerta presentata con successo" (UC_GI_2), "Dati dell'immobile salvati con successo" and "Dati dell'immobile aggiornati con successo" (SC_GCI_1).

---

## 5. Flutter

`src/app/` is the citizens' Android app. `src/webapp/` is the web app for municipalities, installers, regions and admins (`MAP.md`).

### 5.1 Code shared between the app and the web app

Data models, the API client, login and the map are shared (SDD 3.1, 3.3.3.1).

Fixed (issue #6): the shared code is the local Flutter package `brightside_core` in `src/shared/`. The app and the web app depend on it with `brightside_core: {path: ../shared}` and import `package:brightside_core/brightside_core.dart`.

| File | Content |
|---|---|
| `lib/api/api_client.dart` | `ApiClient({required String baseUrl, http.Client? client})`: `get(path)`, `post(path, body)`, `put(path, body)`, `delete(path)`, all returning the decoded JSON; `token` for the `Authorization` header (3.4) |
| `lib/api/api_exception.dart` | `ApiException(code, message, fields)` (4.1) |
| `lib/auth/session.dart` | `Session`: `token`, `role`, `isLoggedIn`, `save()`, `load()`, `logout()`, kept with `shared_preferences` |

> TODO (skeleton owners): data models and the map widget, when they are written. CI checks the package in the `shared` job (5.5).

### 5.2 Screens

There is one view per RAD boundary object, named as in 2.4 and placed in its subsystem's folder (1.1).

> TODO (skeleton owners): folder layout inside `lib/` (for example `lib/municipality/campaign_creation_form_view.dart`).

### 5.3 `<Name>GUI` components

Each SDD GUI component is the Flutter code of one subsystem, under the subsystem's code name: `UserGUI` → `user`, `AdminGUI` → `admin`, `CitizenGUI` → `citizen`, `MunicipalityGUI` → `municipality`, `RegionGUI` → `region`, `InstallerGUI` → `installer`, `AssistantGUI` → `assistant`. The app contains `user`, `citizen` and `assistant`; the web app contains `user`, `admin`, `municipality`, `region` and `installer` (SDD 3.3.1).

> TODO (skeleton owners): whether a component is only a folder, or also a class or library that exposes the subsystem's views.

### 5.4 Loading and errors (`RNF_US_1`)

Fixed: every action gets visual feedback (`RNF_US_1`). Forms highlight invalid fields and keep the valid ones (UC_GCO_1, UC_GR_4, UC_GI_2). Messages are the ones in section 4. The assistant shows the AI notice when it opens (`RNF_LE_4`). Maps show the OpenStreetMap attribution.

> TODO (skeleton owners): shared widgets for loading, errors and confirmations, and the state management library.

### 5.5 Style rules (Checkstyle)

CI runs the style check on every part (`ci.yml`): `ruff check` and `ruff format` on the backend, with the rules in `src/backend/ruff.toml`; `flutter analyze` and `dart format` on `src/app/`, `src/webapp/` and `src/shared/`.

Each Flutter project keeps the `analysis_options.yaml` created by `flutter create` (`flutter_lints`).

> TODO (team members): shared, stricter `analysis_options.yaml` for every Flutter project, and fix the code that breaks it.

---

## 6. Allowed libraries

Every new library is listed in the pull request with what it is for (`AGENTS.md`), and the reviewer checks it against this table. A library that is not in the table is added here in the same pull request. CI warns when `requirements*.txt` or `pubspec.yaml` change.

| Part | Allowed now | Source |
|---|---|---|
| Backend | Python 3.12, Flask, Flask-SQLAlchemy (ORM), Flask-Migrate (migrations), Flask-Cors, psycopg2-binary (PostgreSQL driver), python-dotenv (loads `.env` for `flask run`) | `ci.yml`, SDD, issue #4 |
| Backend dev | ruff, pytest, pytest-cov, pytest-mock | `ci.yml` |
| Database | PostgreSQL (Neon), pgvector | SDD |
| Flutter | Flutter stable, `material_ui` (Material widgets: replaces `package:flutter/material.dart`, deprecated since Flutter 3.47), `flutter_map`, `http` (HTTP client), `shared_preferences` (session on the device) | SDD, issues #6 and #8 |
| Flutter dev | `flutter_test`, `flutter_lints`, `mockito`, `build_runner` (mock generation) | `ci.yml`, issue #6 |
| CI only | `lcov_cobertura` (turns the Flutter coverage report into Cobertura XML, installed by the Flutter jobs) | `ci.yml` |

Versions are pinned in `src/backend/requirements.txt` and `requirements-dev.txt`.

> TODO (team members): token library, password hashing, the `pgvector` Python package, the state management library.

---

## 7. Test data

No personal data in the repository (`MAP.md`). Only test data are sent to the LLM (SDD 3.3.3.2). The names come from the RAD scenarios (3.4.1) and are fictional. The values are data the user sees, so they stay in Italian.

| Item | Data |
|---|---|
| One account per role | citizen "Giulia" (SC_GCI_15); municipality: Comune di Cicciano, contact "Giuseppe" (SC_GCO_1); installer: SoleSud S.r.l., Salerno, contact "Vincenzo" (SC_GR_4, SC_GI_1); region: Regione Campania, operator "Paolo" (SC_GR_4); admin: TODO (team members) |
| Municipalities | Cicciano (SC_GCO_1); Ottaviano (campaign "Ottaviano Solare 2027", SC_GI_1). TODO (team members): provinces, e-mails |
| Open campaign | "Cicciano Solare": at least 50 enrollments, packages "Solo impianto" and "Impianto + batteria" (SC_GCO_1). TODO (team members): dates |
| Property | Giulia's home: annual consumption 3,200 kWh (SC_GCI_15). TODO (team members): address, roof type and orientation, available area, contracted power |
| Energy sheet | generated from Giulia's home (SC_GCI_15). TODO (team members): values |
| Lot | "Lotto 2" of "Ottaviano Solare 2027": 12 homes, 54 kWp, both packages, offers close on 20/03/2027 (SC_GI_2). TODO (team members): coordinates |

> TODO (team members): usernames and passwords for the test accounts (never real ones), VAT numbers and PEC addresses, and where the seed data live and how they are loaded.
