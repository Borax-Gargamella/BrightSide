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

Skeleton files at the root of `src/backend/` (issue #4): `app.py` (`create_app(config)`, the application factory), `config.py` (`Config`, `TestConfig`), `extensions.py` (`db`, `migrate`), `errors.py` (section 4). `create_app` registers every Flask `Blueprint` defined at module level in a module of `controllers/`, so a new endpoint module needs no other wiring. Endpoint modules are named `<area>_api.py` (`controllers/health_api.py`). `controllers/auth.py` (issue #12) has no blueprint: it holds the decorators `login_required` and `role_required(*roles)` that protect the endpoints (3.4). `create_app` also creates the one `AuthenticationService` of the application, in `app.extensions`, and stops with an error when `SECRET_KEY` is not set.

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
- Issue #45: `CampaignLotViewService` (GI) reads the installer and the municipalities through `RegionController`, the campaigns and lots through `MunicipalityController`, and the enrollments of the lots through `CitizenController`; `InstallerDAO` is not used by UC_GI_1. A read the user waits for runs inside `reading()` (`dao/base.py`), which turns any `SQLAlchemyError` into `DatabaseConnectionError` (UC_GI_1 2.b1).
- Issue #47: `OfferSubmissionService` (GI) reads the installer through `RegionController.get_installer` and the lot, with its campaign, municipality and packages, through `MunicipalityController.get_lot` (issue #46); the offers are read and saved by `InstallerDAO` (`get_offer`, `save_offer`). A lot is in the operating area under the same rule as the campaigns of UC_GI_1.
- The RAD models objects for six use cases only (UC_GI_1, UC_GCI_15, UC_GCO_1, UC_GR_4, UC_AI_1, UC_GI_2). Any other control class needs approval before it is created (`AGENTS.md`).

Decided (issue #5): one DAO per subsystem, as in the SDD. Each subsystem has `dao/<code>_dao_interface.py` with the abstract class `<Name>DAOInterface` (Persistence Interface) and `dao/<code>_dao.py` with `<Name>DAO(<Name>DAOInterface)` (Persistence), for example `dao/municipality_dao.py` with `MunicipalityDAO`. A DAO holds the SQLAlchemy session (`db.session` by default). The interfaces start empty: each feature issue adds its methods. Writes go inside `with transaction():` (`dao/base.py`), which commits, rolls back on error and raises `DataPersistenceError` for database errors.

Exception approved by the PMs (issue #12): `UserDAO.find_profile_id(credentials_id, role)` reads the id of the `Citizen`, `Municipality`, `Installer` or `Region` linked to some credentials, although those entities belong to other DAOs. Login needs only that id, so this one read-only query does not go through the other subsystems' interfaces. In the same way `UserDAO.find_citizen_summary(citizen_id)` reads the first name, last name, e-mail and ISEE band of a citizen, for the cards of the app's "Profilo" page (`GET /api/user/me`; ISEE band instead of the municipality since issue #13).

Decided (issue #13): `UserController` (`services/user/user_controller.py`) is the class through which the other subsystems create `Credentials` (SDD 3.2.2): `create_credentials(username, role, password=None) -> tuple[Credentials, str]` (generates the password when None; saves them with `UserDAO.save_credentials(username, password_hash, role)`), `new_credentials(username, role, password=None) -> tuple[Credentials, str]` (same, but unsaved, for a caller that saves them with its profile) and `username_exists(username)`. `CitizenController` (`services/citizen/citizen_controller.py`) is the facade of the citizen subsystem: `register(first_name, last_name, email, password, isee_band) -> {"citizen_id"}` and `update_isee_band(citizen_id, isee_band) -> {"isee_band"}`, on `CitizenDAO.email_exists(email)`, `create_citizen(citizen_data, credentials)` and `update_isee_band(citizen_id, isee_band)`. Registration saves the e-mail in lower case and the credentials together with the citizen in one transaction, so no credentials are left without a citizen; a duplicate refused by the database (two requests at once) is a `409` like any other duplicate e-mail.

Decided (issue #35): `RegionController` (`services/region/region_controller.py`) is the facade of the region subsystem: `default()`, `get_authenticated_municipality(municipality_id)`, `register_installer(installer_data, region_id)` (delegated to `InstallerRegistrationService`) and `list_installers(region_id)`. It gets the `UserController` of 1.1 in its constructor (one on the database of the request when None), because the credentials belong to the user subsystem. `RegionDAO` adds `vat_number_exists(vat_number)`, `save_installer(installer)` and `list_installers(region_id)`. `save_installer` saves the installer and its new credentials (built with `UserController.new_credentials`) in one transaction, as the citizen registration does, so no credentials are left without an installer and `UserController` needs no `delete_credentials`. A database that cannot be reached, or that drops the connection (SQLAlchemy `OperationalError` or `InterfaceError`), is a `DatabaseConnectionError` (503) in the methods of `RegionDAO` (UC_GR_4, flow 4.c1); any other refused write stays a `DataPersistenceError` (500) of `transaction()`. The same holds when the rollback of `transaction()` fails too. `UserDAO.find_credentials` also turns those connection errors into `DatabaseConnectionError`, because UC_GR_4 checks the PEC through `UserController.username_exists`; login and the citizen registration therefore give 503 too when the database cannot be reached.

Decided (issue #36): `AdminController` (`services/admin/admin_controller.py`) is the facade of the admin subsystem: `default()`, `create_region(name, email)` and `list_regions()`. It gets the `UserController` of 1.1 in its constructor (one on the database of the request when None). `AdminDAO` has `region_email_exists(email)` (ignoring case), `save_region(region)` and `list_regions()` (by name, ignoring case). As for the installers of issue #35, `save_region` saves the region and its new credentials (built with `UserController.new_credentials`) in one transaction, instead of `create_credentials` followed by `delete_credentials` when the region cannot be saved: no credentials are left without a region, and `services/user/` did not change in that issue (issue #38 then added `UserController.reset_password` and `change_username`, see below). The connection errors are `DatabaseConnectionError` (503) in `AdminDAO`, as in `RegionDAO`.

Decided (issue #37): `RegionController` adds `create_municipality(name, province, email, region_id)` and `list_region_municipalities(region_id)` (RF_GR_5), and keeps its `UserController` as `user_controller`, the same object it passes to `InstallerRegistrationService`. The issue asked for `UserController.create_credentials(email, Role.MUNICIPALITY)`, deleted again if the municipality cannot be saved; as for the installers (issue #35) and the regions (issue #36), the credentials are built with `UserController.new_credentials` and saved with the municipality by `RegionDAO.save_municipality(municipality)` in one transaction, so no credentials are left without a municipality and `services/user/` did not change in that issue. `RegionDAO` adds `municipality_exists(name, province)` (the name ignoring case, across every region) and `list_municipalities(region_id=None)`: without a region it still lists every municipality for the properties of the citizens (issue #15), with a region only the municipalities of that region. The connection errors are `DatabaseConnectionError` (503), as for the installers. Known limit: no database constraint makes name and province unique (no migration), so two identical requests at the same instant may both be saved; the controller checks before the write, and again after a refused write.

Decided (issue #38): the admin changes a region and its credentials (RF_GA_2). RF_GU_2 and RF_GU_3 ask that the region changes its credentials and its profile through the admin: the request of the region happens outside the system (PEC or e-mail to the admin), and the admin applies it on "Regione" of the web app; the system has no request form for the region. `AdminController` adds `update_region(region_id, name, email)` and `regenerate_region_credentials(region_id)`, both on the region read with `AdminDAO.get_region(region_id)` (None when no region has the id, so the private `_region(region_id)` raises `NotFoundError` "Regione non trovata" before any other check). `update_region` cleans and checks the fields as `create_region`; the username follows the e-mail: `UserController.change_username(credentials, username)` changes it without saving, and the existing `AdminDAO.save_region(region)` saves region and credentials in one transaction, so the region logs in with the new e-mail and no more with the old one. The region's own e-mail, unchanged ignoring case, is not a conflict; an e-mail of another region or account is a `409`, checked before the write and again after a refused write, as in `create_region`. `regenerate_region_credentials` calls `UserController.reset_password(credentials_id) -> str`, which generates a password with `CredentialsManager.generate_password()`, saves only its hash with the new `UserDAO.update_password_hash(credentials_id, password_hash) -> bool` (False when the id does not exist, then `NotFoundError`; connection errors are `DatabaseConnectionError`, 503) and returns the password in clear text once; it is never stored or logged. The login code (`AuthenticationService`, `controllers/auth.py`, `controllers/user_api.py`, `UserDAO.find_credentials`) does not change. Known limit: the tokens already issued to the region stay valid until they expire (3.4), after a new e-mail or new credentials too, because login and the token check are not changed by this issue.

Decided (issue #49): the citizen changes their profile (RF_GCI_13) and their credentials (RF_GCI_11) from the "Profilo" page of the app. `CitizenController` adds `get_profile(citizen_id)`, `update_profile(citizen_id, first_name, last_name)` and `update_credentials(citizen_id, current_password, new_password, new_email)`, all on the citizen read with `CitizenDAO.get_authenticated_citizen(citizen_id)` (a citizen that no longer exists is a `401`, as for `update_isee_band`). `update_profile` checks the names as `register` and changes only them. `update_credentials` always asks for the current password; the new password and the new e-mail are optional (None keeps them), but at least one must change. The checks run in this order and nothing is changed until they all pass: the formats of every field together (current password not empty, new password with the rule of the registration, new e-mail valid, of at most 255 characters, saved without the spaces around it and in lower case; nothing to change is a `400` on both new fields); an e-mail of another citizen or account is a `409` (the citizen's own e-mail in another case is not a change and not a conflict); the current password, through `UserController`: `change_password(credentials, current_password, new_password)` when there is a new password, else `check_password(credentials, password)`. A wrong current password is a `400` on `current_password`, not a `401`, so that the app does not log the citizen out. `change_password` sets only the salted hash of the new password and does not save it, like `change_username` of issue #38; no password is ever logged. The username follows the e-mail through `change_username`, and the new `CitizenDAO.save_citizen(citizen)` saves the citizen and its credentials in one `transaction()`, as `AdminDAO.save_region` does: either both are saved or neither is. An e-mail saved by another request between the check and the write is a `409` too, checked again after the refused write, as in `register`. Known limits: the token of the device stays valid after the change, and so do the other tokens already issued to the citizen, until they expire (3.4), as for the regions of issue #38; there is no limit to the attempts with a wrong current password, because no `RateLimitError` exists yet.

Known limit (issue #36): the system supports only one region, Campania, with its five provinces. The admin can create the account of any region, which can log in, but the rest of the system knows only Campania: the operating areas of the installers (2.2; `OPERATING_AREAS` in `services/region/installer_data_validator.py`, `OperatingAreas` in the web app), the geographic filter and the campaigns of UC_GI_1 (`PROVINCES` in `services/installer/campaign_lot_view_service.py`, the ISTAT list in `services/installer/campania_municipalities.py`) and the messages that name Campania. Another region therefore cannot register installers of its own territory, and its installers see no campaigns. No data cross regions: an installer sees only the campaigns of municipalities of its own region. Supporting more regions needs a new issue (the regions, provinces and municipalities of each region, operating areas and filter computed from the user's region).

> TODO (PMs): decide whether the admin may create only the Campania account until more regions are supported, or whether the limit above is enough for now.

Decided (issue #39): `CitizenController` reads the campaigns through `MunicipalityController`, which it gets in its constructor (`CitizenController(dao, user_controller, region_controller=None, map_service=None, municipality_controller=None, clock=today_in_rome)`; one on the database of the request, with the same clock, when None). The municipalities of a citizen are those of their properties: `CitizenDAO.list_municipality_ids(citizen_id)` reads them from `Property.municipality_id`. `CitizenDAO` adds `count_campaign_enrollments(campaign_ids)` (the "Adesioni" of the app mockup), `list_energy_sheets(citizen_id)`, `enrollment_exists(energy_sheet_id, campaign_id)` (active enrollments only), `save_enrollment(enrollment)` and `list_enrollments(citizen_id)`; `MunicipalityDAO` adds `list_open_campaigns(municipality_id)`, and its `get_campaign` loads the packages too. Every read runs inside `reading()` (503 when the database cannot be read). The statuses are brought up to date with the existing `MunicipalityController.update_status()` (issue #45) before every read: the issue asked for a new `update_status(campaign, today)`, which would repeat the transitions that `CampaignStatusManager` already stores. There is no unique constraint on `enrollment` (no migration): two identical requests at the same instant may both be saved.

Decided (issue #40): the enrollments belong to Citizen Management, so `MunicipalityController.list_enrollments(municipality_id, campaign_id)` reads them through `CitizenController.list_campaign_enrollments(campaign_id)`. `CitizenController` already imports `MunicipalityController` (issue #39), so the municipality one gets it as an optional constructor argument (`MunicipalityController(dao, region_controller, clock=today_in_rome, citizen_controller=None)`, the type imported only under `TYPE_CHECKING`) and, when None, builds it on first use in the private `_citizen()` with a local import: `CitizenController(CitizenDAO(), UserController(UserDAO()), municipality_controller=self)`, kept for the next calls; passing `self` stops the citizen one from building another `MunicipalityController`. The campaign is read first with `MunicipalityDAO.get_campaign`: a campaign that does not exist and one of another municipality both give 403 "Campagna non disponibile per il tuo Comune", so the response does not reveal which ids exist (as in issues #39 and #45), and the enrollments are not read. The statuses of the campaigns are not brought up to date before this read. The list holds no names or e-mails of the citizens: `CitizenController` builds the dictionaries and `MunicipalityController` returns them unchanged.

Decided (issue #46): lot management (RF_GCO_6). `MunicipalityController` reads the enrollments through `CitizenController.list_campaign_enrollment_details(campaign_id)` (a new method, so that the contract of `list_campaign_enrollments` of issue #40 does not change) and asks `InstallerController.lot_has_offers(lot_id)` whether a lot has offers, which counts them with `InstallerDAO.count_offers(lot_id)` (withdrawn offers too). `InstallerController` imports `MunicipalityController`, so the municipality one gets it as one more optional constructor argument, as for `citizen_controller`: `MunicipalityController(dao, region_controller, clock=today_in_rome, citizen_controller=None, installer_controller=None)`, built on first use in the private `_installer()` with a local import, as `InstallerController(region_controller, self, self._citizen())`; the constructor keeps `region_controller` and `clock` as attributes for that and for the offers deadline. `InstallerController` gets an optional `dao` (`InstallerDAOInterface`, an `InstallerDAO` on the database of the request when None); its other code does not change. Exception to the table above, mandated by the issue: `MunicipalityDAO.save_lot(lot, enrollment_ids)` and `delete_lot(lot_id)` also write `Enrollment.lot_id`, which belongs to `CitizenDAO`, so that a lot, its `lot_package` rows and its members change in one `transaction()`. `save_lot` sets `lot_id` only on enrollments of the lot's campaign, `ACTIVE`, in no lot or already in this one; when fewer rows than the ids change (another request took an enrollment after the checks), it raises `ConflictError` "Adesione già inserita in un altro lotto" on `enrollment_ids` and nothing is saved. Lots are refused only on a `CANCELLED` campaign; a `SCHEDULED`, `OPEN` or `CLOSED` one accepts them, and the offers deadline has no bound but "after today". The name of a lot is set at creation only (the issue's `update_lot` has no name) and need not be unique in the campaign. Second exception, for the review of PR #67: before changing or deleting a saved lot, `save_lot` and `delete_lot` lock the lot row (`SELECT ... FOR UPDATE`) and, in the same transaction and before any write, read its status and count its offers in the `offer` table (any status, as `InstallerDAO.count_offers`), which belongs to `InstallerDAO`; a lot no longer `OPEN` or with an offer raises `ConflictError` "Lotto non modificabile: le offerte sono chiuse" or "Lotto non modificabile: ha già ricevuto offerte" (409) and nothing is written. On PostgreSQL an offer insert takes a `FOR KEY SHARE` lock on the lot row through the `offer.lot_id` foreign key, which conflicts with `FOR UPDATE`, so an offer and a change of its lot are serialized without changing the offer code (issue #47); SQLite ignores `FOR UPDATE` but runs one write transaction at a time. The controller still checks with `InstallerController.lot_has_offers` first, for an early answer. A new lot needs no check. Known limits: withdrawn enrollments keep their `lot_id`, so the saved `member_count` may differ from the active members; nothing closes a lot on its offers deadline yet (UC_GI_2, issue #47). `docs/spec/models/class.puml` does not exist yet: the names come from 2.2.

Decided (issue #74): the region changes the profile of its municipalities (RF_GR_1, RF_GU_3). `RegionController` adds `update_municipality(region_id, municipality_id, name, province, email) -> {"id", "name", "province", "email", "message"}` on the municipality read with the existing `RegionDAO.get_authenticated_municipality(municipality_id)`: the private `_region_municipality(region_id, municipality_id)` raises `ForbiddenError` "Comune non disponibile per la tua Regione" (RAD wording TODO) when no municipality has the id or another region registered it, before any other check, so a region cannot tell the municipalities of other regions from ids that do not exist. The fields are cleaned and checked as in `create_municipality` (issue #37), through the private `_clean_municipality(name, province, email)` extracted from it and `_validate_municipality`; `_check_duplicates` gets the keyword flags `check_place` and `check_email`, both true for `create_municipality`, whose behaviour does not change. The municipality's own name (ignoring case) and province, and its own PEC (ignoring case), are not checked, so they are never a conflict; another municipality with the same name and province, or a PEC already used as a username, is a `409`, checked before the write and again after a refused write. The PEC is the username: when it changes, the existing `UserController.change_username(municipality.credentials, email)` of issue #38 changes it without saving (no new `UserController` method), and the new `RegionDAO.update_municipality(municipality)` saves municipality and credentials in one `transaction()`, with the connection errors as `DatabaseConnectionError` (503) as in `save_municipality`; the municipality then logs in with the new PEC only, and its password does not change. Known limits: the tokens already issued to the municipality stay valid until they expire (3.4), after a new PEC too, as for the region (issue #38); `get_authenticated_municipality` reads without `reading()`, so a database that cannot be reached while the municipality is read gives 500 instead of 503 (no DAO change beyond `update_municipality`). A new name or province changes which installers see the campaigns of the municipality (their operating area is a province), with no warning: accepted. RF_GR_3 says "delete or disable": deleting a municipality is out of the scope of issue #74, which only disables it.

### 1.2 External service connectors (`external/`)

| Service | Connector | Notes |
|---|---|---|
| Map service (OpenStreetMap) | `MapServiceClient` | the backend does the geocoding, at most one request per second, and saves the coordinates after the first search; the clients only download tiles (SDD 3.3). Nominatim search API, no key; the User-Agent comes from `MAPS_USER_AGENT` (issue #11) |
| LLM (Gemini) | `LlmClient` | no data that identifies the citizen (`RNF_LE_5`); static FAQ fallback after 10 s (`RNF_AF_7`) |
| PVGIS | `PvgisClient` | backend only: PVGIS does not accept calls from a browser (SDD 3.3). `PVcalc` of API v5.3, no key; the whole call is abandoned after 20 s (issue #19) |
| E-mail API | `EmailClient` | notifications only; credentials are sent by PEC (SDD 3.3) |

Decided (issue #19): as for the DAOs (1.1), each connector has `external/<name>_client_interface.py` with the abstract class `<Name>ClientInterface` and `external/<name>_client.py` with `<Name>Client(<Name>ClientInterface)`, for example `external/pvgis_client.py` with `PvgisClient`. Services depend on the interface, so tests can pass a mock and the provider can be replaced (`RNF_IN_4`). Connectors call HTTP APIs with `requests` (6) and turn every failure of the service (timeout, HTTP error, unexpected response) into `ExternalServiceError` (4.1). They never log request URLs or parameters, which can hold a citizen's location (`RNF_LE_5`). urllib3, the library under `requests`, logs every request URL at DEBUG level: a connector whose URLs hold personal data adds a filter to the urllib3 loggers that redacts them, as `external/pvgis_client.py` does for the `PVcalc` query (at import, and again before every call for loggers created later). For the same reason a connector raises `ExternalServiceError` `from None` when the original exception (a `requests` error) can mention the URL, so that a logged traceback cannot show it.

Decided (issue #19), PVGIS:
- `PvgisClientInterface.annual_yield_per_kwp(latitude, longitude, tilt, azimuth) -> float` returns `outputs.totals.fixed.E_y` of `PVcalc` (kWh per kWp per year), asked with `peakpower=1` and `loss=14`.
- `requests` limits each step (connect, each read), not the whole call, and nothing limits the DNS lookup. The call therefore runs in its own thread, and the client stops waiting after 20 s in total, inside the 30 s of `RNF_PE_1` (3). Calls are never queued, so one stuck in the DNS lookup cannot delay the others; at most 8 may still be running, abandoned ones included (8 threads in all), and beyond that a new call fails at once with `ExternalServiceError`. The thread reads the body one byte per read (a larger read blocks until it is full, so the deadline would never be checked) and closes the download once the 20 s have passed (bodies over 1 MB are refused too), so a server that sends a byte every few seconds cannot keep the thread alive; with the step limits (5 s to connect, 15 s per read), an abandoned call ends at the latest one read after the deadline, or when the DNS lookup gives up.
- Module functions in `external/pvgis_client.py` turn the `Property` fields (2.2) into PVGIS angles. They ignore case, spaces and hyphens, and raise `InvalidDataError` on the field for a missing or unknown value.

| Function | Values (degrees) |
|---|---|
| `orientation_to_azimuth(roof_orientation)` | sud 0, sud-est −45, est −90, nord-est −135, nord 180, nord-ovest 135, ovest 90, sud-ovest 45 |
| `tilt_from_roof_type(roof_type)` | a falda 30, piano 10, a shed 30 |

- Errors: coordinates outside −90…90 and −180…180, or rejected by PVGIS with HTTP 400 (for example at sea), raise `InvalidDataError` on `latitude` and `longitude`. A status other than 2xx is decided by its code alone, before the body is read, so a slow or broken error body cannot hide a 400. A tilt outside 0…90 or an azimuth outside −180…180 is a programming error (`ValueError`). Redirects are not followed, because they would send the coordinates to another address: a 3xx, any other failure, and an `E_y` that is not a finite number ≥ 0 raise `ExternalServiceError("pvgis")`.

Decided (issue #11), map service:
- `MapServiceClientInterface.geocode(address, municipality) -> tuple[float, float]` returns the latitude and longitude of the first match of the Nominatim search (`https://nominatim.openstreetmap.org/search`, `q="<address>, <municipality>"`, `format=json`, `countrycodes=it`, `limit=1`, header `Accept-Language: it`). The callers save the coordinates (SDD 3.3).
- The User-Agent is `MAPS_USER_AGENT` (`.env.example`), `BrightSide/0.1` when it is empty: the Nominatim usage policy asks for one that names the application.
- At most 4 calls at once, queued or running: a new call first takes one of 4 slots, and fails at once with `ExternalServiceError` when they are all taken, before it waits or queues anything. The worker (below) gives the slot back when it has finished with the call, whether it sent the request or dropped it.
- At most one request per second for the whole process, and never two at once, as the Nominatim usage policy asks. One worker thread sends every request, one at a time, in the order the callers queued them. It starts a request at least 1 s after the previous one started and at least 1 s after it ended. "Start" is the call to `requests.get`: DNS lookup, connection and TLS take a different time for each request, but requests never overlap, so Nominatim never gets two at once. A caller waits for the worker to reach its call and for its 1 s; when its request has not started within 5 s, it fails with `ExternalServiceError`. The worker checks the call again after the 1 s wait and right before `requests.get`, and drops a call that has passed its 5 s without sending anything. With several backend processes the limit applies to each one.
- Timeout 10 s for the connection and for each read (issue #11). The caller stops waiting after 20 s in total, DNS lookup and slow headers included. In the worst case the request starts within 5 s (above) and the answer comes 20 s later: 25 s, inside the 30 s of `RNF_PE_1` (3). At the same 20 s the worker shuts down the request's connection, so a server that trickles its headers or its body cannot keep the only worker busy; `requests` gives no access to its socket, so an audit hook on `socket.connect` hands the worker's socket to a timer. The worker also reads the body one byte per read and stops once the 20 s have passed (bodies over 100 KB are refused).
- Unlike PVGIS, calls are queued: `requests` cannot stop a DNS lookup, so while the worker is stuck in one, the calls behind it fail at their 5 s and are never sent, and new calls are refused once the 4 slots are taken. There is only ever one worker thread, plus a timer while a request runs. When the lookup finally answers after the 20 s, the connection is refused, so that request is never sent either: nothing reaches Nominatim after its caller has had its error.
- Errors: an empty address or municipality, or one longer than 200 characters, raises `InvalidDataError` on `address` or `municipality` without calling Nominatim. No match raises `InvalidDataError("Indirizzo non trovato")` on `address` (issue #11). A status other than 2xx (redirects are not followed, as for PVGIS), a timeout, any other failure, and a body that is not a list of results with valid coordinates raise `ExternalServiceError("maps")` with the message "Impossibile connettersi al Servizio Mappe, riprovare più tardi" (4.2, UC_GI_1 4.b1).

> TODO (team members): the RAD defines `MapServiceClient` and `LlmClient` (as boundary objects), but nothing for e-mail: confirm `EmailClient`. Choose Brevo or Mailjet.

Keys and settings come from `.env` and are listed in `.env.example`: `DATABASE_URL`, `SECRET_KEY`, `LLM_API_KEY`, `EMAIL_API_KEY`, `MAPS_USER_AGENT`. `CORS_ORIGINS` lists the allowed origins, comma-separated; empty or `*` allows every origin and is for development only.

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
| Test | `test_tc_<uc>_<k>_<short>` (`MAP.md`); for a requirement with no test cases yet, `test_rf_<code>_<n>_<short>` (issue #12); for a non-functional requirement, `test_rnf_<code>_<n>_<short>` (issue #34) | `'TC_<UC>_<k> <short>'` (`MAP.md`); for a requirement with no test cases yet, `'RF_<CODE>_<N> <short>'`; for a non-functional requirement, `'RNF_<CODE>_<N> <short>'` (issue #34) |

The tables below use the Python spelling. Dart uses the same words in `lowerCamelCase` (`opening_date` → `openingDate`).

### 2.2 Entities and attributes (RAD 3.4.3.4)

Every entity has the primary key `id`. Foreign keys are named `<entity>_id` (`campaign_id`). Models are in `src/backend/models/`, one module per entity (issue #5).

| Entity | Attributes (type) |
|---|---|
| `Credentials` | `username` (str, unique), `password_hash` (str, salted hash only), `role` (Role), `active` (bool, default true) |
| `Installer` | `company_name`, `vat_number` (unique, 11 digits), `certified_email`, `contact_person`, `operating_area` (str). `operating_area` is the name of the whole region, «Campania», or of one of its provinces: «Avellino», «Benevento», «Caserta», «Napoli», «Salerno» (issue #35; the forms show «Campania - Tutte le province» and «Provincia di …»). `certified_email` is saved in lower case and is the username of the installer's credentials (issue #35) |
| `Region` | `name`, `email` (str). `email` is saved in lower case and is the username of the region's credentials (issue #36); when the admin changes it, the username changes with it, in the same transaction (issue #38) |
| `Municipality` | `name`, `province`, `email` (str). `province` is the code of the province: `AV`, `BN`, `CE`, `NA`, `SA` for the provinces of `Installer.operating_area` (issue #45); the web app shows it as «Napoli (NA)» (issue #37). Name and province together are unique, the name ignoring case: checked in the code, not by the database (issue #37). `email` is the PEC of the municipality, saved in lower case, and is the username of its credentials (issue #37) |
| `Citizen` | `first_name`, `last_name`, `email` (str, unique); `isee_band` (IseeBand, optional). No municipality since issue #13 (migration `0003`): a citizen can own properties in several municipalities (PMs). The municipalities of a citizen are those of their properties (PMs, 02/12/2026) |
| `Property` | `address`, `roof_type`, `roof_orientation` (str); `available_area`, `contracted_power`, `annual_consumption`, `latitude`, `longitude` (float); `municipality_id` (int, optional foreign key to `Municipality`, migration `0004`). Everything but `address` is optional until the citizen fills it in |
| `EnergySheet` | `generation_date` (date); `system_size` (float); `battery_benefit`, `incentives`, `rec_zone` (str) |
| `Campaign` | `name` (str); `opening_date`, `closing_date` (date); `min_enrollments` (int); `status` (CampaignStatus) |
| `Package` | `name`, `description` (str) |
| `Lot` | `name` (str); `member_count` (int); `total_power_kwp`, `latitude`, `longitude` (float); `status` (LotStatus); `offers_closing_date` (date) |
| `Offer` | `price_per_kwp` (float); `warranty_years`, `installation_days` (int); `status` (OfferStatus) |
| `Enrollment` | `enrollment_date` (date); `status` (EnrollmentStatus). One active enrollment per energy sheet and campaign; the energy sheet is of a property in the municipality of the campaign (issue #39) |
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
| `Citizen` owns `Property`; an `EnergySheet` belongs to a `Property` and a `Citizen` | `property.citizen_id`, `energy_sheet.property_id`, `energy_sheet.citizen_id` |
| `Property` is in a `Municipality` (PMs, 02/12/2026) | `property.municipality_id` (optional; IMP-14a makes it required when a property is added or its address changes) |
| `Municipality` publishes `Campaign`; `Campaign` contains `Lot` | `campaign.municipality_id`, `lot.campaign_id` |
| `Campaign` admits `Package`; `Lot` requires `Package` | tables `campaign_package`, `lot_package` |
| `Installer` submits `Offer` for a `Lot` | `offer.installer_id`, `offer.lot_id`, one offer per installer and lot |
| `Citizen` joins `Campaign` with a `Package` and an `EnergySheet` | `enrollment.citizen_id`, `campaign_id`, `package_id`, `energy_sheet_id` (optional), `lot_id` (optional, set when lots are formed) |
| `Conversation` contains `Question`; `Question` has one `Answer`; `Answer` cites `KnowledgeBaseContent` | `question.conversation_id`, `answer.question_id` (unique), table `answer_content` |

> TODO (team members): confirm the associations above when `docs/spec/models/class.puml` is added, and whether `Conversation` must be linked to the citizen (`RNF_LE_5`).

Enum members are in English. The label the user sees is in Italian.

| Enum | Members → label shown to the user |
|---|---|
| `CampaignStatus` | `SCHEDULED` "Programmata", `OPEN` "Aperta", `CANCELLED` "Annullata", `CLOSED` "Chiusa" (statechart of `Campaign`, `docs/spec/models/sc_campaign.puml`). The time transitions (`SCHEDULED` → `OPEN` on the opening date, `SCHEDULED` or `OPEN` → `CLOSED` after the closing date) are stored by `CampaignStatusManager` before the campaigns are listed (issue #14) |
| `Role` | `CITIZEN` "Cittadino", `MUNICIPALITY` "Comune", `INSTALLER` "Installatore", `REGION` "Regione", `ADMIN` "Amministratore" (SDD 3.2.2) |
| `IseeBand` | `LOW` "fino a 9.530 €", `LOWER_MIDDLE` "da 9.530 a 20.000 €", `UPPER_MIDDLE` "da 20.000 a 40.000 €", `HIGH` "oltre 40.000 €"; null when the citizen prefers not to say (RF_GCI_12). Thresholds proposed in issue #5, TODO (team members): confirm |
| `LotStatus` | `OPEN` "Offerte aperte", `CLOSED` "Offerte chiuse" (UC_GI_2) |
| `OfferStatus` | `SUBMITTED` "Presentata", `WITHDRAWN` "Ritirata" (UC_GI_2); TODO (team members): other values |
| `EnrollmentStatus` | `ACTIVE` "Attiva", `WITHDRAWN` "Ritirata" (proposed in issue #5); TODO (team members): confirm |
| `QuestionCategory` | `IN_SCOPE`, `OUT_OF_SCOPE`, `PERSONAL_ESTIMATE` (entity `Question`) |

> TODO (team members), RAD inconsistencies: `Offer` has a single `price_per_kwp`, while UC_GI_2 asks for one price per package; issue #47 uses the single price (`docs/spec/test/cp_UC_GI_2.md`), so the RAD needs aligning. Issue #5 added `Credentials.role` and `active`; the admin is a `Credentials` row with role `ADMIN` and no profile. Update the RAD.

### 2.3 Control objects → classes in `services/` (RAD 3.4.3.3)

| Class | Module | Role |
|---|---|---|
| `CredentialsManager` | `services/user/credentials_manager.py` | generates credentials and hashes passwords with a salt, for admin, region and citizen flows: `hash_password(password)`, `check_password(credentials, password)`, `generate_password()` (12 characters with upper case, lower case, digit and symbol, from `secrets`) (issue #13) |
| `UserController` | `services/user/user_controller.py` | credentials of every account (1.1, issue #13, not in the RAD); RF_GA_2, RF_GU_2: `reset_password(credentials_id) -> str` (a generated password, only its hash saved, returned once in clear text; `NotFoundError` for an unknown id) and, RF_GU_3, `change_username(credentials, username)` (not saved: the caller saves it with the profile) (issue #38); RF_GCI_11: `check_password(credentials, password) -> bool` and `change_password(credentials, current_password, new_password)` (`InvalidDataError` "La password attuale non è corretta" on `current_password` for a wrong current password; otherwise sets the hash of the new password, not saved: the caller saves it with the profile) (issue #49) |
| `CitizenController` | `services/citizen/citizen_controller.py` | RF_GCI_12, RF_GCI_3: registration and ISEE band (1.1, issue #13, not in the RAD); RF_GCI_1: properties (issue #15): `list_properties`, `add_property`, `update_property`, `remove_property`. It reads the name of the municipality through `RegionController.get_municipality` and geocodes the address with `MapServiceClientInterface` on insert, and on edit when the address or the municipality changes or the property has no coordinates. Both are optional constructor arguments, the real ones by default. RF_GCI_4, RF_GCI_5: `list_campaigns(citizen_id)`, `get_campaign(citizen_id, campaign_id)`, `join_campaign(citizen_id, campaign_id, package_id, energy_sheet_id)`, `list_enrollments(citizen_id)`, `list_energy_sheets(citizen_id)` (issue #39); RF_GCO_4: `list_campaign_enrollments(campaign_id)` for the municipality, without ownership check (issue #40); RF_GCO_6: `list_campaign_enrollment_details(campaign_id)`, without ownership check (issue #46); RF_GCI_2: yearly consumption, `update_consumption` (issue #16); RF_GCI_7: `calculate_plant(citizen_id, property_id)` through `PlantCalculationService` (issue #51); RF_GCI_13, RF_GCI_11: `get_profile(citizen_id)`, `update_profile(citizen_id, first_name, last_name)`, `update_credentials(citizen_id, current_password, new_password, new_email)` (1.1, issue #49) |
| `EnergySheetGenerationService` | `services/citizen/energy_sheet_generation_service.py` | UC_GCI_15: `EnergySheetGenerationService(dao, citizen_id, plant_calculation=None, clock=today_in_rome)`, built by the routes of `controllers/citizen_api.py` with `CitizenDAO()` and the `user_id` of the token (no method in `CitizenController`); when `plant_calculation` is None it builds `PlantCalculationService(PvgisClient())` itself, as `CitizenController` does, so the routes import nothing from `external/`; `start_sheet_generation(property_id)`, `check_data_completeness(property_data)`, `generate_energy_sheet(property_data)` and `cancel_generation()` (2.5); `get_energy_sheet(energy_sheet_id)` for `EnergySheetView`, a method outside SD_GCI_15 (issue #48). Its own property and sheet checks: 404 for an unknown id, 403 "Operazione non consentita" for a property or a sheet of another citizen (issue #48) |
| `PlantCalculationService` | `services/citizen/plant_calculation_service.py` | RF_GCI_7: size of the photovoltaic system, `calculate_plant(property)` with PVGIS: the smaller of `annual_consumption / annual_yield` and `available_area / 6` (6 m² per kWp), rounded down to 0.5 kWp, at least 1 kWp; note "La potenza impegnata potrebbe dover essere aumentata" when the consumption needs more than `contracted_power` (issue #51, not in the RAD) |
| `CampaignCreationService` | `services/municipality/campaign_creation_service.py` | UC_GCO_1: `start_campaign_creation()`, `determine_initial_status(opening_date)`, `create_campaign(campaign_data, municipality_id)`; checks that every package is among `get_available_packages()` (test plan TC_GCO_1_9). "Today" comes from a clock passed to the constructor (issue #14) |
| `CampaignValidator` | `services/municipality/campaign_validator.py` | UC_GCO_1: `validate_campaign_data(campaign_data)`. Every field is checked first and the invalid ones are reported together; the dates are compared only when every field is valid (issue #14) |
| `CampaignStatusManager` | `services/municipality/campaign_status_manager.py` | SCD_GCO_1: `update_statuses()`, the time transitions of `Campaign` (issue #14, not in the RAD) |
| `MunicipalityController` | `services/municipality/municipality_controller.py` | facade of Municipality Management (1.1): `get_available_packages()`, `create_campaign(campaign_data, municipality_id)` (same order as `CampaignCreationService`), `list_campaigns(municipality_id)` (issue #14, not in the RAD); `list_open_campaigns(municipality_ids)` (issue #39); `list_enrollments(municipality_id, campaign_id)` (RF_GCO_4, issue #40), with the optional constructor argument `citizen_controller` (1.1); `get_enrollment_map(municipality_id, campaign_id)` (RF_GCO_4, issue #43); `enrollment_statistics(municipality_id, campaign_id)` (RF_GCO_4, issue #41; low-ISEE share and minimum threshold, issue #42); RF_GCO_6: `get_lot(lot_id)`, `list_campaign_lots(municipality_id, campaign_id)`, `create_lot(municipality_id, campaign_id, name, enrollment_ids, offers_closing_date)`, `update_lot(municipality_id, lot_id, enrollment_ids, offers_closing_date)`, `delete_lot(municipality_id, lot_id)`, with the optional constructor argument `installer_controller` (1.1, issue #46) |
| `RegionController` | `services/region/region_controller.py` | facade of Region Management (1.1): `get_authenticated_municipality(municipality_id)` (issue #14, not in the RAD); `register_installer(installer_data, region_id)`, `list_installers(region_id)`, `default()` (issue #35); `get_municipality(municipality_id)` and `list_municipalities()` for the properties of the citizens (issue #15, agreed with the PMs); RF_GR_5: `create_municipality(name, province, email, region_id) -> {"municipality_id", "username", "password", "message"}` (texts without the spaces around them, the province in upper case, the PEC in lower case as the username; name and PEC required, of at most 255 characters, the PEC `text@domain.extension`; the province one of `AV`, `BN`, `CE`, `NA`, `SA`; every invalid field reported together; a municipality with the same name and province, or a PEC already used as a username, is a `ConflictError`; the password is generated, returned once in clear text and never stored or logged) and `list_region_municipalities(region_id) -> [{"id", "name", "province", "email"}]` (issue #37); RF_GR_1, RF_GU_3: `update_municipality(region_id, municipality_id, name, province, email) -> {"id", "name", "province", "email", "message"}` (a municipality of another region, or one that does not exist, is a `ForbiddenError`, checked first; then the cleaning, checks and conflicts of `create_municipality`, the municipality's own values excluded; a new PEC is also the new username, through `UserController.change_username`) (issue #74) |
| `InstallerRegistrationService` | `services/region/installer_registration_service.py` | UC_GR_4: `register_installer(installer_data, region_id) -> {"installer_id", "username", "password", "message"}`. Texts without the spaces around them, the PEC in lower case; a PEC already used as a username is a `ConflictError`; the password is generated, returned once in clear text and never stored or logged (issue #35) |
| `InstallerDataValidator` | `services/region/installer_data_validator.py` | UC_GR_4: `validate_installer_data(installer_data)` (every field required; company name, PEC and contact person of at most 255 characters; VAT number of 11 digits; PEC `text@domain.extension`; operating area among those of 2.2; every invalid field reported together) and `check_vat_number(vat_number)` (duplicate VAT number) (issue #35) |
| `AdminController` | `services/admin/admin_controller.py` | facade of Admin Management (1.1), RF_GA_1: `create_region(name, email) -> {"region_id", "username", "password", "message"}` (texts without the spaces around them, the e-mail in lower case as the username; name and e-mail required, of at most 255 characters, the e-mail `text@domain.extension`; every invalid field reported together; an e-mail already used by a region or by any account is a `ConflictError`; the password is generated, returned once in clear text and never stored or logged), `list_regions() -> [{"id", "name", "email"}]`, `default()` (issue #36, not in the RAD); RF_GA_2: `update_region(region_id, name, email) -> {"id", "name", "email", "message"}` (fields as `create_region`; the username follows the e-mail; the region's own e-mail is not a conflict) and `regenerate_region_credentials(region_id) -> {"region_id", "username", "password", "message"}` (through `UserController.reset_password`; the password is returned once and never stored or logged); `NotFoundError` "Regione non trovata" for an unknown id, before any other check (issue #38) |
| `CampaignLotViewService` | `services/installer/campaign_lot_view_service.py` | UC_GI_1 |
| `InstallerController` | `services/installer/installer_controller.py` | facade of Installer Management (1.1): `search_campaigns`, `get_campaign_lots`, `get_operating_area` (issue #45); RF_GCO_6: `lot_has_offers(lot_id)`, with the optional constructor argument `dao` (issue #46) |
| `OfferSubmissionService` | `services/installer/offer_submission_service.py` | UC_GI_2 and RF_GI_2: `start_offer_submission`, `submit_offer`, `update_offer`, `withdraw_offer` (5 and 2.5). One offer per installer and lot: a withdrawn offer is submitted again on the same row. The deadline is checked with the date and time of Europe/Rome; a closed lot counts as past its deadline (issue #47) |
| `OfferValidator` | `services/installer/offer_validator.py` | UC_GI_2: `validate_offer(offer_data, lot, now)`, step 4: `price_per_kwp` a number > 0, `warranty_years` and `installation_days` whole numbers > 0 (`InvalidDataError` with every wrong field), then the offer deadline, accepted until the end of `offers_closing_date` (`ConflictError`) (issue #47) |
| `AssistantSupportService` | `services/assistant/assistant_support_service.py` | UC_AI_1 |
| `AuthenticationService` | `services/user/authentication_service.py` | RF_GU_1, RF_GU_4: `login(username, password)`, `logout(token)`, `verify_token(token)`, `describe_user(user)` (issue #12, not in the RAD) |
| `QuestionValidator` | `services/assistant/question_validator.py` | UC_AI_1 |
| `QuestionClassifier` | `services/assistant/question_classifier.py` | UC_AI_1 |
| `ContentRetriever` | `services/assistant/content_retriever.py` | UC_AI_1 |
| `AnswerGenerator` | `services/assistant/answer_generator.py` | UC_AI_1 |

Suffixes: a `Service` coordinates a use case; a `Validator`, `Classifier`, `Retriever`, `Generator` or `Manager` does one task for a service.

### 2.4 Boundary objects → Flutter views (RAD 3.4.3.2)

| View | Client · subsystem | Use case |
|---|---|---|
| `MyPropertiesView` | app · citizen; "I miei immobili". Since issue #48 each property card also has "Genera scheda" (`selectProperty`, UC_GCI_15 step 1), disabled with a progress indicator until the summary arrives; incomplete data open the warning "Dati dell'immobile incompleti" with the message of the API, "Dati mancanti:" and the labels of the missing data, and "Completa dati immobile" (`PropertyFormView`), "Inserisci consumi annui" (`ConsumptionView`) and "Chiudi" (flow 2.a1). No "DATI OK" / "INCOMPLETO" badge of the mockup | UC_GCI_15 |
| `PlantCalculationView` | app · citizen; photovoltaic system of a property, opened from its card with "Calcola impianto" | none (RF_GCI_7, issue #51, not in the RAD) |
| `PropertyFormView` | app · citizen; adds or changes a property: Indirizzo and Comune required, tipologia and orientamento del tetto, superficie disponibile and potenza impegnata optional. Saving goes back with the saved property (issue #15) | UC_GCI_15 |
| `PropertyDetailsView` | app · citizen; details of a property, opened by a tap on its card in `MyPropertiesView`: "Modifica" (opens `PropertyFormView`), "Rimuovi" (with confirmation) and "Genera scheda", which starts the same flow as the card (issue #48; disabled, with a progress bar, until the summary arrives); "Schede energetiche", which when opened lists the energy sheets of the property ("Scheda del GG/MM/AAAA", size in kWp; "Nessuna scheda energetica generata" when there are none), each opening `EnergySheetView` (issue #48); "Inserisci consumi" / "Modifica consumi" opens `ConsumptionView` (issue #16) | UC_GCI_15 |
| `ConsumptionView` | app · citizen; yearly consumption of a property, opened with "Inserisci consumi" / "Modifica consumi" from `PropertyDetailsView`, which then shows the new value, and from the property card in `MyPropertiesView` | none (RF_GCI_2, issue #16, not in the RAD) |
| `EnergySheetGenerationView` | app · citizen; "Scheda Energetica", pushed with the summary of complete data: "RIEPILOGO DATI REGISTRATI" (Indirizzo, Tipologia del tetto, Orientamento del tetto, Superficie disponibile, Potenza impegnata, Consumi annui), "Genera scheda" and "Annulla". While saving, `LoadingIndicator` with "Generazione della scheda in corso…" and both buttons disabled; then the success message in a SnackBar and "OPERAZIONE COMPLETATA", the message, "Associata all'immobile … e al tuo profilo." "Torna a I miei immobili" and "Vedi la scheda" (`EnergySheetView`); on an error `ErrorMessage` with "Riprova" and "Annulla". Data refused by the calculation of the system (`isRefusedData`, 4.2) show the message of the API, without "Dati mancanti:", with "Completa dati immobile" (`PropertyFormView` of the property; once saved the page closes and gives the property back to the caller) and "Annulla", no "Riprova". An expired session (401) clears the session and opens the login page (`openLoginAfterExpiry`, as `CampaignsView`). "Annulla" and "Torna a I miei immobili" go back to the shell (issue #48) | UC_GCI_15 |
| `EnergySheetView` | app · citizen; "Scheda Energetica", a saved energy sheet: the address, "Data di generazione" (`GG/MM/AAAA`), "Potenza consigliata dell'impianto" (kWp), "Beneficio della batteria", "Incentivi", "Zona della comunità energetica", "Non disponibile" for the empty data. `EnergySheetView({citizenGui, energySheetId})`, opened by `openEnergySheet(context, gui, energySheetId)` (issue #48, not in the RAD) | UC_GCI_15 |
| `AssistantAccessButton` | app · assistant; on every screen after the login, never on a screen where the citizen is not logged in yet (login, registration, "Arrivederci!"), and as a help icon next to form fields | UC_AI_1 |
| `AssistantConversationView` | app · assistant | UC_AI_1 |
| `StaticFaqView` | app · assistant | UC_AI_1 |
| `HomeView` | app · citizen; "Home" tab of the home shell | none (issue #7, not in the RAD) |
| `CampaignsView` | app · citizen; "Campagne" tab of the home shell. Since issue #39 the open campaigns of the citizen's municipalities as cards (app mockup, page 14): "Campagne aperte pubblicate dai tuoi Comuni:", name, status badge, "Comune di … (NA)", "Scadenza" and "Adesioni" (active enrollments / threshold), "Pacchetti", "Seleziona Campagna"; "Nessuna campagna aperta nei tuoi Comuni" when empty | none (RF_GCI_4, issues #7 and #39, not in the RAD) |
| `CampaignDetailsView` | app · citizen; pushed by "Seleziona Campagna", title "Campagne Comunali": "← Elenco Campagne", name, municipality, "Apertura", "Scadenza", "Adesioni", "Soglia minima", the admitted packages with their description and "Aderisci" (only while the campaign is open; "La campagna è chiusa: non è più possibile aderire." otherwise) | none (RF_GCI_4, issue #39, not in the RAD) |
| `EnrollmentView` | app · citizen; pushed by "Aderisci": "← Dettaglio Campagna", "1. Scegli il Pacchetto di Adesione:", "2. Scheda Energetica Allegata:" (the energy sheets of the citizen's properties in the municipality of the campaign; one package or one sheet is already chosen), "Aderisci". Without such a sheet: "Genera prima la scheda energetica di un immobile" and "Vai ai miei immobili" ("Immobili" tab). Errors under "ATTENZIONE!", with a red border on the section named in `fields`. After the enrollment the outcome of the app mockup (page 16): "ADESIONE REGISTRATA", "Scheda energetica inviata alla campagna “…”.", "Pacchetto", "Adesioni aggiornate", "Torna alle Campagne" | none (RF_GCI_5, issue #39, not in the RAD) |
| `ProfileView` | app · user; "Profilo" tab of the home shell. Since issue #12 it starts with the citizen's card (initials, name, e-mail; no municipality since issue #13), which is not a button and has the exit door (logout) at its top right. Since issue #13 the "Situazione economica" card follows, with "Fascia: <label>" and "AGGIORNA", which opens the list of the bands (RF_GCI_3); the "ISEE valido" badge of the UI spec is not shown, because the expiry of the ISEE is not stored. Since issue #49 the rows "Modifica dati personali" (RF_GCI_13: Nome and Cognome) and "Cambia password" (RF_GCI_11, subtitle "Email e password di accesso": Email, Password attuale, Nuova password with the rule of the registration and "Lascia vuoto per non cambiarla", Conferma nuova password) open their form under the row, one at a time, with "Salva" and "Annulla"; the profile is read with `GET /api/citizen/profile` when a form opens, with `LoadingIndicator`, or `ErrorMessage` with "Riprova". Required fields and the confirmation of the new password are checked on the device; while saving the fields are disabled and "Salva" shows the progress; the errors of the backend go under their fields, or in a SnackBar; a 401 opens the login page. A saved form shows the message of the backend, closes and reads the cards again. Without `CitizenGUI` the "Modifica dati personali" row still says "In arrivo" | none (issue #7, not in the RAD; RF_GCI_11, RF_GCI_13) |
| `RegistrationView` | app · citizen; "Crea il tuo account", opened by "Registrati" on the login page (app UI spec, page 2): Nome, Cognome, Email, Password, Conferma Password (checked on the device), Fascia ISEE as a list of the four bands plus "Preferisco non indicarla" instead of the upload box of the UI spec; no Comune. After the registration: "Registrazione completata" and back to the login | none (RF_GCI_12, issue #13, not in the RAD) |
| `MunicipalityDashboardView` | webapp · municipality | UC_GCO_1 |
| `CampaignCreationFormView` | webapp · municipality | UC_GCO_1 |
| `EnrollmentMonitoringView` | webapp · municipality; "Monitoraggio Adesioni", opened from a campaign of MunicipalityDashboardView: counters, list and map of the enrollments; from the menu, without a campaign, "Seleziona una campagna da Gestione Campagne" | none (RF_GCO_4, SC_GCO_4, issue #44, not in the RAD) |
| `LotManagementView` | webapp · municipality; "Gestione Lotti", opened by "Gestisci lotti" on a campaign of MunicipalityDashboardView: the form "NUOVO LOTTO" / "MODIFICA LOTTO «…»" (Nome del lotto, Scadenza offerte from tomorrow, the summary of the chosen enrollments, "Crea lotto" or "Salva modifiche", "Annulla"), "ADESIONI LIBERE (n)" with checkboxes, "LOTTI (n)" with "Modifica" and "Elimina" (disabled, with the reason, for a closed lot or a lot with offers), the filters "Pacchetto" and "Lotto", and the map of the enrollments and of the lot centres; without a campaign, "Seleziona una campagna da Gestione Campagne" | none (RF_GCO_6, issue #46, not in the RAD) |
| `InstallerManagementView` | webapp · region; "Gestione Installatori": "ALBO INSTALLATORI ABILITATI", the table of the installers of the region (as cards below 640 px) and "+ Registra installatore" (issue #35) | UC_GR_4 |
| `InstallerRegistrationFormView` | webapp · region; "Modulo registrazione nuovo installatore": Nome Azienda, Partita IVA (11 cifre), PEC Aziendale, Referente Aziendale, Area Operativa (list of 2.2), "Genera Credenziali" and "Annulla"; after the registration it shows `RegistrationOutcomeView` (issue #35) | UC_GR_4 |
| `RegistrationOutcomeView` | webapp · region; `RegistrationOutcomeView({title, message, username, password, note, onBack})`: the message, username and password each with "Copia", the note on how to send them and "Torna all'elenco". The password is shown only here. `title` and `note` change for the other accounts that the region or the admin registers (issue #35) | UC_GR_4 |
| `RegionView` | webapp · admin; page "Regione" (`Routes.region`): "REGIONI REGISTRATE", the table of the regions (Nome, E-mail) and "+ Nuova Regione"; the form "Modulo creazione account Regione" with Nome and E-mail, "Genera Credenziali" and "Annulla"; after the creation `RegistrationOutcomeView` with the title "Credenziali della nuova Regione" and the note "Inviare le credenziali all'indirizzo e-mail istituzionale della Regione." The three parts take turns on the same page (issue #36). Issue #38 adds the column "Azioni" with "Modifica", which opens the same form filled in with the region, titled "Modifica account Regione" and with "Salva modifiche" (the list is read again and "Regione aggiornata con successo" shown in a SnackBar), and "Nuove credenziali", which asks "Generare nuove credenziali per «…»? La password attuale non funzionerà più." with "Annulla" and "Genera", then shows `RegistrationOutcomeView` with the title "Nuove credenziali della Regione" | none (RF_GA_1, RF_GA_2, not in the RAD) |
| `MunicipalityManagementView` | webapp · region; page "Gestione Comuni" (`Routes.municipalities`): "COMUNI REGISTRATI", the table of the municipalities of the region (Nome, Provincia, E-mail PEC) and "+ Registra Comune"; the form "Modulo registrazione nuovo Comune" with Nome, Provincia (the five provinces of 2.2) and E-mail PEC, "Genera Credenziali" and "Annulla"; after the registration `RegistrationOutcomeView` with the title "Credenziali del nuovo Comune" and the note "Inviare le credenziali alla PEC del Comune dalla casella PEC della Regione." The three parts take turns on the same page, as in `RegionView` (issue #37). Each municipality has "Modifica" in the column "Azioni" of the table, or on its card below 640 px, which opens the same form filled in, with the title "Modifica account Comune" and "Salva modifiche" (issue #74) | none (RF_GR_5, RF_GR_1, not in the RAD) |
| `InstallerCampaignsView` | webapp · installer | UC_GI_1 |
| `LotDetailsView` | webapp · installer | UC_GI_1 |
| `OfferSubmissionFormView` | webapp · installer; "OFFERTA: LOTTO …", in place of the list of the lots: the lot (members, power, packages), Prezzo per kWp (€), Anni di garanzia, Giorni per l'installazione, "Avanti" and "Annulla". With a submitted offer it shows it with "Modifica" (the form filled in) and "Ritira" (with a confirmation) (issue #47) | UC_GI_2 |
| `OfferSummaryView` | webapp · installer; the summary of the offer with "Conferma" and "Annulla", which goes back to the lots without saving (issue #47) | UC_GI_2 |
| `LoginView` | shared · user; first page of the app and of the web app | none (RF_GU_1, issue #12, not in the RAD) |
| `GoodbyeView` | shared · user; "Arrivederci!" page after the logout | none (RF_GU_4, issue #12, not in the RAD) |
| `LogoutButton` | shared · user; "Esci" in the app bar of the web app (the app logs out from the exit door of the profile card) | none (RF_GU_4, issue #12, not in the RAD) |

Approved by the PMs (issue #12): `LoginView`, `GoodbyeView` and `LogoutButton` are in `brightside_core` (5.1), because both clients use them. Below 900 px of width `LoginView` and `GoodbyeView` follow the app's UI spec, from 900 px the web app's; both use the colours of the UI specs, the same in the app and the web app. `GoodbyeView` has an "Accedi" button that the UI specs do not have. The pages before the login (`LoginView`, `GoodbyeView`, and the registration of issue #13) have no `AssistantAccessButton` (app UI spec, pages 1, 2 and 11; rule fixed by the PMs on 30/11/2026): the assistant is available only after the login.

Approved by the PMs (issue #7): `HomeView`, `CampaignsView` and `ProfileView` are the pages of the app's "Home", "Campagne" and "Profilo" tabs, which the RAD does not model as boundary objects. The tabs follow the PMs' UI spec: "Home", "Immobili" (`MyPropertiesView`), "Campagne", "Profilo". The RAD needs updating.

### 2.5 Methods from the sequence diagrams (RAD 3.4.4.1)

Services and DAOs are Python (snake_case); views are Dart (lowerCamelCase).

**SD_GCO_1, Campaign Creation**

| Owner | Method |
|---|---|
| `MunicipalityDashboardView` | `selectNewCampaign()`, `showConfirmation()` |
| `CampaignCreationService` | `start_campaign_creation()`, `create_campaign(campaign_data, municipality_id)`, `determine_initial_status(opening_date)`. `municipality_id` is the `user_id` of the token (issue #14): the diagram does not show it |
| `CampaignValidator` | `validate_campaign_data(campaign_data)`: required fields filled in, `name` of at most 255 characters (test plan TC_GCO_1_13), `min_enrollments` an integer > 0, ISO dates, `opening_date >= today`, `closing_date >= opening_date` (the same day is allowed). `campaign_data` keys: `name`, `opening_date`, `closing_date`, `min_enrollments`, `package_ids` |
| `CampaignCreationFormView` | `showForm(packages)`, `enterDataAndConfirm(name, openingDate, closingDate, minEnrollments, packages)`, `highlightDatesAndShowWarning()`, `highlightFieldsAndShowError()`, `showSystemError(message)`, `showMessage(message)`, `selectCancel()`, `closeFormAndReturnToDashboard()` |
| `MunicipalityGUI` (web app) | `getAvailablePackages()`, `createCampaign(data)`, `listCampaigns()` (issue #14); `listEnrollments(campaignId)`, `getEnrollmentStatistics(campaignId)`, `getEnrollmentMap(campaignId)` (issue #44) |
| municipality DAO | `get_available_packages()`, `save_campaign(campaign_data, status, municipality)` (inside `transaction()`; `DataPersistenceError` when a package id is no longer in the database); issue #14 adds `list_campaigns(municipality_id)` and `update_campaign_statuses(today)` |
| region DAO | `get_authenticated_municipality(municipality_id)`, reached through `RegionController` |

**SD_GCI_15, Energy Sheet Generation**

| Owner | Method |
|---|---|
| `MyPropertiesView` | `selectProperty(propertyId)` (on the public `MyPropertiesViewState`), `showIncompleteDataWarning()`, `redirectToUserArea()`. Issue #48: the last two are static, `showIncompleteDataWarning(context, gui, property, error)` (the missing data are the `fields` of the `INVALID_DATA` error; returns the property saved from the form or the consumption screen, or null) and `redirectToUserArea(context)` (back to the first route, the shell), so that `PropertyDetailsView` and `EnergySheetGenerationView` use them too |
| app, `energy_sheet_generation_view.dart` | `openSheetGeneration(context, gui, property, {userGui, onAnswered})`: steps 1.1-2.3 for the card and the details (issue #48): `CitizenGUI.startSheetGeneration`, then `EnergySheetGenerationView`, the warning of 2.a1, the login page after a 401 (`openLoginAfterExpiry` with `userGui`; without it, the SnackBar), or a SnackBar for any other error; `onAnswered` when the summary request ends. It returns the property saved from the warning or from "Completa dati immobile" of `EnergySheetGenerationView`, null otherwise. `MyPropertiesView` and `PropertyDetailsView` take an optional `userGui` and pass it on |
| `EnergySheetGenerationService` | `start_sheet_generation(property_id) -> {"property_data": {"id", "address", "roof_type", "roof_orientation", "available_area", "contracted_power", "annual_consumption"}}`: `InvalidDataError` with the missing fields when the data are incomplete (flow 2.a1, test plan TC_GCI_15_1–6, issue #48); `generate_energy_sheet(property_data) -> {"energy_sheet_id", "message"}`: only `property_data["id"]` is used, the property is read again, its owner and completeness checked again, the size taken from `PlantCalculationService.calculate_plant(property)` before any write (a PVGIS failure saves nothing), `generation_date` today in Europe/Rome; each call adds a sheet (issue #48); `check_data_completeness(property_data) -> list[str]` (address, roof type and orientation, available area, contracted power, annual consumption, in this order; the address and the roof values are missing when None or empty, also only spaces, the numbers when None; no check of the values, issue #48), `cancel_generation()` (no effect and no route: nothing is written before the confirmation, issue #48); `get_energy_sheet(energy_sheet_id)`, a method outside SD_GCI_15 added by issue #48, `-> {"id", "generation_date", "system_size", "battery_benefit", "incentives", "rec_zone", "property_id", "address"}` |
| `EnergySheetGenerationView` | `showDataSummary(propertyData)`, `confirmGeneration()`, `showError(message)`, `showMessage(message)`, `showConfirmation()`, `selectCancel()`, on the public `EnergySheetGenerationViewState`. Issue #48: `showDataSummary` and `showConfirmation` build the summary and the confirmation; `selectCancel()` calls `MyPropertiesView.redirectToUserArea` without calling the server (1.a2 `cancel_generation()` has no route) |
| citizen DAO | `get_property_data(property_id)` (the same read as `get_property`, issue #48), `get_authenticated_citizen(citizen_id)` (`citizen_id` is the `user_id` of the token, which the diagram does not show; issue #48), `save_energy_sheet(property_data, property, citizen)` (inside `transaction()`; `property_data` also holds `generation_date` and `system_size`, put there by the service; `battery_benefit`, `incentives` and `rec_zone` saved empty; issue #48). Issue #48 adds `get_energy_sheet(energy_sheet_id)`, with its property loaded |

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

**UC_GR_4, Generate Installer Credentials** (no sequence diagram; names of issue #35)

| Owner | Method |
|---|---|
| `InstallerManagementView` | `selectRegisterInstaller()` |
| `InstallerRegistrationFormView` | `enterDataAndGenerateCredentials()`, `highlightFieldsAndShowError(error)`, `showCredentials(registered)`, `selectCancel()` |
| `InstallerRegistrationService` | `register_installer(installer_data, region_id)`; `region_id` is the `user_id` of the token |
| `InstallerDataValidator` | `validate_installer_data(installer_data)`, `check_vat_number(vat_number)`. `installer_data` keys: `company_name`, `vat_number`, `certified_email`, `contact_person`, `operating_area` |
| `RegionGUI` (web app) | `registerInstaller(data)`, `listInstallers()` |
| region DAO | `vat_number_exists(vat_number)`, `save_installer(installer)`, `list_installers(region_id)` |

Issue #15 adds `list_municipalities()` to the region DAO, by name, for the "Comune" list of a property.

**RF_GR_5, Generate Municipality Credentials** (no use case; names of issue #37)

| Owner | Method |
|---|---|
| `MunicipalityManagementView` | `selectNewMunicipality()`, `enterDataAndGenerateCredentials()`, `highlightFieldsAndShowError(error)`, `showCredentials(registered)`, `selectCancel()`, `backToList()` |
| `RegionController` | `create_municipality(name, province, email, region_id)`, `list_region_municipalities(region_id)`; `region_id` is the `user_id` of the token |
| `RegionGUI` (web app) | `createMunicipality(data)`, `listMunicipalities()` |
| region DAO | `save_municipality(municipality)`, `municipality_exists(name, province)`, `list_municipalities(region_id=None)` |

`municipality_exists`, `list_region_municipalities`, the `region_id` argument of `list_municipalities`, the data classes of the web app (`MunicipalityData`, `MunicipalityRegistered`, `MunicipalitySummary`) and `Provinces` are not named by issue #37: they were approved by the human with its plan.

**RF_GCI_4, RF_GCI_5, Campaigns and Joining** (no use case; names of issue #39)

| Owner | Method |
|---|---|
| `CitizenController` | `list_campaigns(citizen_id)`, `get_campaign(citizen_id, campaign_id)`, `join_campaign(citizen_id, campaign_id, package_id, energy_sheet_id)` (checks in this order: the ids, the campaign among those of the citizen's municipalities, open after `update_status()` and with today between its opening and closing dates (a failed status update is only logged, PR #64 review), the package admitted, the energy sheet of the citizen and of a property in the municipality of the campaign, no active enrollment of that sheet in the campaign; the active enrollments counted before the save, so that a failed count saves nothing; `ACTIVE`, dated today), `list_enrollments(citizen_id)`, `list_energy_sheets(citizen_id)`; `citizen_id` is the `user_id` of the token |
| `MunicipalityController` | `update_status()` (issue #45), `get_campaign(campaign_id)`, `list_open_campaigns(municipality_ids)` |
| `CitizenGUI` (app) | `listCampaigns()`, `getCampaign(id)`, `joinCampaign(campaignId:, packageId:, energySheetId:)`, `listEnergySheets()` |
| municipality DAO | `list_open_campaigns(municipality_id)`, `get_campaign(campaign_id)` |
| citizen DAO | `list_municipality_ids(citizen_id)`, `count_campaign_enrollments(campaign_ids)`, `list_energy_sheets(citizen_id)`, `enrollment_exists(energy_sheet_id, campaign_id)`, `save_enrollment(enrollment)`, `list_enrollments(citizen_id)` |

`list_municipality_ids`, `count_campaign_enrollments` and `MunicipalityController.list_open_campaigns` are not named by issue #39: they read the municipalities of the citizen, the "Adesioni" of the app mockup and the campaigns of several municipalities at once.

**RF_GCO_4, Enrollments list** (no use case; names of issue #40)

| Owner | Method |
|---|---|
| `CitizenController` | `list_campaign_enrollments(campaign_id)` → `[{"enrollment_date", "status", "package", "address", "isee_band"}]`: every status, the latest first; `address` of the property of the energy sheet, `""` without one; `isee_band` the name of the band or None; no names or e-mails |
| `MunicipalityController` | `list_enrollments(municipality_id, campaign_id)`: 403 for an unknown or foreign campaign, otherwise the list of `CitizenController.list_campaign_enrollments`; `municipality_id` is the `user_id` of the token. Private `_citizen()` (1.1) |
| citizen DAO | `list_campaign_enrollments(campaign_id)`: every enrollment of the campaign, ordered by `enrollment_date` and then id, both descending, with package, citizen, energy sheet and its property loaded (an enrollment without an energy sheet is kept) |

`MunicipalityController`'s `citizen_controller` argument, `_citizen()` and the message constant `CAMPAIGN_NOT_OWNED_MESSAGE` are not named by issue #40: they wire the two facades without an import cycle (1.1).

**RF_GCO_4, Enrollments map** (no use case; names of issue #43)

| Owner | Method |
|---|---|
| `MunicipalityController` | `get_enrollment_map(municipality_id, campaign_id)` → `{"points": [{"latitude", "longitude", "package", "status"}], "without_location"}`: 403 for an unknown or foreign campaign; the points come from `CitizenController.list_campaign_enrollment_details`, of any status, the latest first; an enrollment whose property has no latitude or no longitude, or that has no energy sheet, is counted in `without_location`. No geocoding: `MapServiceClient` is not called (1.2) |

`get_enrollment_map` is not named by issue #43, which names only the route: it was approved with the plan of the issue.

**RF_GCO_4, Enrollment statistics** (no use case; names of issue #41)

| Owner | Method |
|---|---|
| `MunicipalityController` | `enrollment_statistics(municipality_id, campaign_id)` → `{"by_status": {status: count}, "by_package": {package: count}, "low_isee_share", "active_enrollments", "min_enrollments", "threshold_reached"}`: 403 for an unknown or foreign campaign, and the enrollments are not read; the counts come from `CitizenController.list_campaign_enrollments`; the statuses of the campaigns are not brought up to date first. `by_status` counts the enrollments of any status and has every `EnrollmentStatus` name, in enum order; `by_package` counts only the `ACTIVE` enrollments and has the name of every package admitted by the campaign, by id, then any other package found on an active enrollment. A count with nothing to count is 0. Issue #42 adds, in the same pass over the enrollments: `low_isee_share`, the share of the `ACTIVE` enrollments whose citizen is in `IseeBand.LOW`, a float from 0 to 1 rounded to two decimals, `0.0` without `ACTIVE` enrollments (also when every enrollment is withdrawn); a citizen without an ISEE band counts as not low, and one citizen is one family; `active_enrollments`, equal to `by_status["ACTIVE"]`; `min_enrollments` of the campaign; `threshold_reached`, `active_enrollments >= min_enrollments` |

**UC_GI_1, View Campaigns and Lots** (no sequence diagram; names of issue #45 and of the test plan, `docs/spec/test/cp_UC_GI_1.md`)

| Owner | Method |
|---|---|
| `CampaignLotViewService` | `search_campaigns(installer_id, geo_filter)`, `get_campaign_lots(installer_id, campaign_id)`, `get_operating_area(installer_id)`; `installer_id` is the `user_id` of the token. The filter is read as in 3.1 |
| `InstallerController` | `search_campaigns(installer_id, geo_filter)`, `get_campaign_lots(installer_id, campaign_id)`, `get_operating_area(installer_id)` |
| `InstallerGUI` (web app) | `getOperatingArea()`, `listCampaigns(geoFilter)`, `listLots(campaignId)` |
| `MunicipalityController` | `update_status()` (SCD_GCO_1, also used by `list_campaigns`), `list_open_campaigns_in_provinces(region_id, provinces)`, `get_campaign(campaign_id)`, `list_lots(campaign_id)` |
| `RegionController` | `get_installer(installer_id)` |
| `CitizenController` | `count_lot_enrollments(lot_ids)` |
| municipality DAO | `list_open_campaigns_in_provinces(region_id, provinces)`, `get_campaign(campaign_id)`, `list_lots(campaign_id)` |
| region DAO | `get_installer(installer_id)` |
| citizen DAO | `count_lot_enrollments(lot_ids)`: active enrollments by lot and package name |

**RF_GCO_6, Manual lot management** (no use case; names of issue #46)

| Owner | Method |
|---|---|
| `MunicipalityController` | `get_lot(lot_id)` (no ownership check, for UC_GI_2 / issue #47); `list_campaign_lots(municipality_id, campaign_id)` → `{"campaign": {"id", "name", "status", "closing_date"}, "lots": [lot], "enrollments": [...]}` (active enrollments only; statuses not brought up to date); `create_lot(municipality_id, campaign_id, name, enrollment_ids, offers_closing_date)` (checks in this order: the campaign of the municipality, 403; not cancelled, 409; the fields together, 400; the enrollments of the campaign, 400, active, 400, in no lot, 409; at least one with property coordinates, 400. Then `member_count`, `total_power_kwp` = sum of `system_size` rounded to 2 decimals (0 without an energy sheet), `latitude` and `longitude` = mean of the properties that have both, rounded to 6 decimals, the distinct packages; status `OPEN`); `update_lot(municipality_id, lot_id, enrollment_ids, offers_closing_date)` and `delete_lot(municipality_id, lot_id)` (the lot of the municipality, 403; `OPEN`, 409; no offers, 409; then as `create_lot`, the values computed again and the enrollments left out freed). A lot is `{"id", "name", "member_count", "total_power_kwp", "latitude", "longitude", "status", "offers_closing_date", "packages": [{"id", "name"}], "has_offers", "enrollment_ids"}`, plus `message` after a write. Private `_installer()` (1.1) |
| `CitizenController` | `list_campaign_enrollment_details(campaign_id)` → `[{"id", "enrollment_date", "status", "package_id", "package", "address", "lot_id", "latitude", "longitude", "system_size"}]`, every status, in the order of `list_campaign_enrollments`; no names, e-mails or ISEE bands |
| `InstallerController` | `lot_has_offers(lot_id) -> bool` |
| municipality DAO | `get_lot(lot_id)` (campaign with its municipality, and packages loaded), `save_lot(lot, enrollment_ids)`, `delete_lot(lot_id) -> bool` (1.1); `list_lots(campaign_id)` of issue #45 |
| installer DAO | `count_offers(lot_id)`: every offer of the lot, withdrawn ones too |
| `MunicipalityGUI` (web app) | `listCampaignLots(campaignId)` (`CampaignLotsData`: `LotCampaign`, `ManagedLot`, `LotEnrollment`), `createLot(campaignId, data)` and `updateLot(lotId, data)` (`LotData` → `LotSaved`; `updateLot` sends no name), `deleteLot(lotId)` |
| `LotManagementView` | `reload()`, `toggleEnrollment(enrollment)`, `pickDeadline()`, `createLot()`, `startEdit(lot)`, `saveLot()`, `cancelEdit()`, `confirmDelete(lot)`, `backToCampaigns()` |
| `MunicipalityDashboardView` | `onManageLots` (constructor argument: opens `LotManagementView` for a campaign) |

`list_campaign_lots`, `list_campaign_enrollment_details`, `_installer()`, the `installer_controller` argument and the message constants are not named by issue #46: they give the lots page its data, and wire the facades without an import cycle (1.1). The names of the web app (`MunicipalityGUI` calls, their data classes, the methods of `LotManagementView`, `onManageLots`) were approved by the human with the plan of part 2 of issue #46.

**RF_GA_1, Generate Region Credentials** (no use case; names of issue #36)

| Owner | Method |
|---|---|
| `RegionView` | `selectNewRegion()`, `enterDataAndGenerateCredentials()`, `highlightFieldsAndShowError(error)`, `showCredentials(registered)`, `selectCancel()`, `backToList()` |
| `AdminController` | `create_region(name, email)`, `list_regions()`, `default()` |
| `AdminGUI` (web app) | `createRegion(data)`, `listRegions()` |
| admin DAO | `region_email_exists(email)`, `save_region(region)`, `list_regions()` |

**RF_GA_2, Edit Region Profile and Credentials** (no use case; names of issue #38)

| Owner | Method |
|---|---|
| `RegionView` | `selectEditRegion(region)`, `saveRegionChanges()`, `selectNewCredentials(region)`; `highlightFieldsAndShowError(error)`, `showCredentials(registered)`, `selectCancel()` and `backToList()` as for RF_GA_1 |
| `AdminController` | `update_region(region_id, name, email)`, `regenerate_region_credentials(region_id)`, `_region(region_id)` (private) |
| `UserController` | `reset_password(credentials_id)`, `change_username(credentials, username)` |
| `AdminGUI` (web app) | `updateRegion(regionId, data)` (`RegionData` → the message), `regenerateRegionCredentials(regionId)` (→ `RegionRegistered`) |
| admin DAO | `get_region(region_id)`; `save_region(region)` of RF_GA_1, which also saves a changed region and its username |
| user DAO | `update_password_hash(credentials_id, password_hash)` |

**RF_GCI_11, RF_GCI_13, Change Credentials and Edit Profile** (no use case; names of issue #49)

| Owner | Method |
|---|---|
| `CitizenController` | `get_profile(citizen_id) -> {"first_name", "last_name", "email", "isee_band"}`, `update_profile(citizen_id, first_name, last_name)` (→ the profile and `"message"`), `update_credentials(citizen_id, current_password, new_password, new_email)` (→ `{"email", "message"}`; the order of the checks is in 1.1); `citizen_id` is the `user_id` of the token |
| `UserController` | `check_password(credentials, password)`, `change_password(credentials, current_password, new_password)`; `change_username(credentials, username)` of issue #38 |
| `CitizenGUI` (app) | `getProfile()` (→ `CitizenProfile`), `updateProfile(firstName:, lastName:)` and `updateCredentials(currentPassword:, newPassword:, newEmail:)` (→ the message) |
| citizen DAO | `get_authenticated_citizen(citizen_id)` of UC_GCI_15, `save_citizen(citizen)` |

`get_profile`, `check_password`, `save_citizen` and `CitizenProfile` are not named by issue #49: they were approved by the human with its plan. The private widgets of `ProfileView` (`_PersonalDataForm`, `_CredentialsForm` and their helpers) are internal to the view and are not part of the class diagram.

`get_campaign`, `count_lot_enrollments` and `get_operating_area` are not named by issue #45: they read the header of the lot page, the enrollments of each package (UC_GI_1 mockup, page 2) and the operating area shown under the title of the campaigns. The municipalities of the filter come from the ISTAT list in `services/installer/campania_municipalities.py`, not from the database.

Error outcomes in the sequence diagrams become Python exceptions: `InconsistentDatesError`, `InvalidDataError`, `DatabaseConnectionError`, `DataPersistenceError`, `UngroundedAnswerError`. Failures of third-party services become `ExternalServiceError` (1.2).

**UC_GI_2, Submit Offer** (no sequence diagram; names of issue #47 and of the test plan, `docs/spec/test/cp_UC_GI_2.md`)

| Owner | Method |
|---|---|
| `OfferSubmissionService` | `start_offer_submission(installer_id, lot_id) -> {"lot", "already_submitted", "offer", "message"}`, `submit_offer(installer_id, lot_id, offer_data)`, `update_offer(installer_id, lot_id, offer_data)`, `withdraw_offer(installer_id, lot_id)`, each `-> {"offer", "message"}`; `installer_id` is the `user_id` of the token. `offer_data` keys: `price_per_kwp`, `warranty_years`, `installation_days` |
| `OfferValidator` | `validate_offer(offer_data, lot, now)` |
| `InstallerController` | the four methods of `OfferSubmissionService` |
| `InstallerGUI` (web app) | `startOfferSubmission(lotId)` (`OfferForm`, `OfferLot`), `submitOffer(lotId, input)`, `updateOffer(lotId, input)` (`OfferInput` → `OfferOutcome`), `withdrawOffer(lotId)` |
| `OfferSubmissionFormView` | `showSummary()`, `editOffer(offer)`, `confirm()`, `withdraw()` |
| `MunicipalityController` | `get_lot(lot_id)` of issue #46 |
| municipality DAO | `get_lot(lot_id)` of issue #46, which also loads the campaign's municipality for UC_GI_2 |
| installer DAO | `get_offer(installer_id, lot_id)`, `save_offer(offer)` |

`update_offer` and `withdraw_offer` are RF_GI_2 ("modify or withdraw until the deadline"); UC_GI_2 names only the submission.

---

## 3. REST API

Fixed (SDD 3.1, 3.2.2, 3.3):
- One REST API serves both the app and the web app, over HTTPS only.
- The client sends its access token with every request. The backend checks the token and the role (citizen, municipality, installer, region, admin) and keeps no sessions, except the deny list of the logged-out tokens (3.4).
- The token is signed with `SECRET_KEY` (`.env.example`).
- Every response arrives within 30 s (`RNF_PE_1`). The assistant answers within 10 s in 90% of cases (`RNF_PE_4`).
- Paths and JSON keys are in English.

### 3.1 Prefix per subsystem

Fixed (issue #12): every path starts with `/api/<subsystem>`, with the code names of 1.1: `/api/user`, `/api/admin`, `/api/citizen`, `/api/municipality`, `/api/region`, `/api/installer`, `/api/assistant`. There is no version segment. `/api/health` (issue #4) belongs to no subsystem.

| Endpoint | Request | Response |
|---|---|---|
| `POST /api/user/login` | `{"username", "password"}` | 200 `{"token", "role", "userId"}` |
| `POST /api/user/logout` | token only | 204, no body |
| `GET /api/user/me` | token only | 200 `{"role", "userId"}`; for a citizen also `firstName`, `lastName`, `email` and `iseeBand` (the name of the `IseeBand` or null; issue #13, instead of `municipality` and `province`) |
| `POST /api/citizen/registration` | `{"firstName", "lastName", "email", "password", "iseeBand"}`, no token; `iseeBand` null or missing when the citizen prefers not to say | 201 `{"citizenId"}`. 400 `INVALID_DATA` with the invalid `fields`: every field required but `iseeBand`, valid e-mail, password of 8 to 128 characters with a letter and a digit (the maximum since issue #14, PR #53 review), names and e-mail of at most 255 characters; when only the password is invalid the message is "La password deve avere da 8 a 128 caratteri, con almeno una lettera e una cifra" (issue #14, PR #53 review). 409 `CONFLICT` "Indirizzo e-mail già registrato" on `email` when a citizen or any account already uses it (issue #13) |
| `PUT /api/citizen/profile/isee-band` | `{"iseeBand"}`, citizen token | 200 `{"iseeBand"}`; 400 on `iseeBand` for a value outside `IseeBand` (issue #13) |
| `GET /api/citizen/profile` | citizen token | 200 `{"firstName", "lastName", "email", "iseeBand"}`, `iseeBand` the name of the `IseeBand` or null (RF_GCI_13, issue #49) |
| `PUT /api/citizen/profile` | `{"firstName", "lastName"}`, citizen token. Other keys are ignored: e-mail and password change with `PUT /credentials`, the ISEE band with `PUT /profile/isee-band` | 200 with the profile, as `GET /profile`, and `"message": "Dati personali aggiornati con successo"`. 400 `INVALID_DATA` with `fields` (both required, of at most 255 characters), 500 `DATA_PERSISTENCE_ERROR` (RF_GCI_13, issue #49) |
| `PUT /api/citizen/credentials` | `{"currentPassword", "newPassword", "newEmail"}`, citizen token; `currentPassword` required, `newPassword` and `newEmail` null or missing when they do not change | 200 `{"email", "message": "Credenziali aggiornate con successo"}`; the new e-mail, in lower case, is also the new username; the token of the request stays valid. 400 `INVALID_DATA` on `currentPassword` (missing or wrong), `newPassword` (the rule of the registration), `newEmail`, or on both new fields when nothing changes (4.2); 409 `CONFLICT` "Indirizzo e-mail già registrato" on `newEmail` when another citizen or any account uses it; 500 `DATA_PERSISTENCE_ERROR` (RF_GCI_11, issue #49) |
| `GET /api/municipality/packages` | municipality token | 200 `[{"id", "name", "description"}]`, ordered by id (issue #14) |
| `POST /api/municipality/campaigns` | `{"name", "openingDate", "closingDate", "minEnrollments", "packageIds"}`, municipality token; dates `YYYY-MM-DD`, `packageIds` the ids of `GET /packages`. Other keys are ignored: the municipality is the one of the token | 201 `{"campaignId", "status", "message": "Campagna creata con successo"}`. 400 `INVALID_DATA` or `INCONSISTENT_DATES` with `fields`, 500 `DATA_PERSISTENCE_ERROR` (4.2, issue #14) |
| `POST /api/region/installers` | `{"companyName", "vatNumber", "certifiedEmail", "contactPerson", "operatingArea"}`, region token; `operatingArea` one of the names of 2.2. Other keys are ignored: the region is the one of the token | 201 `{"installerId", "username", "password", "message": "Azienda registrata con successo"}`; `username` is the PEC in lower case and `password` the generated one, in clear text only in this response. 400 `INVALID_DATA` with `fields` (also for a VAT number already registered, test plan TC_GR_4_5), 409 `CONFLICT` on `certifiedEmail` for a PEC already used as a username, 503 `DATABASE_CONNECTION_ERROR` (4.2, issue #35) |
| `GET /api/region/installers` | region token | 200 `[{"id", "companyName", "vatNumber", "certifiedEmail", "contactPerson", "operatingArea"}]`, the installers of the region by company name; no credentials (issue #35) |
| `POST /api/admin/regions` | `{"name", "email"}`, admin token. Other keys are ignored | 201 `{"regionId", "username", "password", "message": "Regione registrata con successo"}`; `username` is the e-mail in lower case and `password` the generated one, in clear text only in this response. 400 `INVALID_DATA` with `fields` (4.2), 409 `CONFLICT` "Indirizzo e-mail già registrato" on `email` when a region or any account already uses it, 503 `DATABASE_CONNECTION_ERROR` (issue #36) |
| `GET /api/admin/regions` | admin token | 200 `[{"id", "name", "email"}]`, every region by name; no credentials (issue #36) |
| `PUT /api/admin/regions/<id>` | `{"name", "email"}`, admin token. Other keys are ignored | 200 `{"id", "name", "email", "message": "Regione aggiornata con successo"}`; the e-mail, in lower case, is also the new username of the region. 404 `NOT_FOUND` "Regione non trovata" for an unknown id, checked first; 400 `INVALID_DATA` with `fields` (4.2), 409 `CONFLICT` "Indirizzo e-mail già registrato" on `email` when another region or account uses it (the region's own e-mail is not a conflict), 500 `DATA_PERSISTENCE_ERROR`, 503 `DATABASE_CONNECTION_ERROR` (issue #38) |
| `POST /api/admin/regions/<id>/credentials` | admin token; no body | 200 `{"regionId", "username", "password", "message": "Nuove credenziali generate con successo"}`; `password` is the new generated one, in clear text only in this response, and the old one stops working. 404 `NOT_FOUND` "Regione non trovata", 500 `DATA_PERSISTENCE_ERROR`, 503 `DATABASE_CONNECTION_ERROR` (issue #38) |
| `POST /api/region/municipalities` | `{"name", "province", "email"}`, region token; `province` one of the codes of 2.2 (lower case accepted). Other keys are ignored: the region is the one of the token | 201 `{"municipalityId", "username", "password", "message": "Comune registrato con successo"}`; `username` is the PEC in lower case and `password` the generated one, in clear text only in this response. 400 `INVALID_DATA` with `fields` (4.2), 409 `CONFLICT` "Comune già registrato nel sistema" on `name` and `province` for a municipality with the same name (ignoring case) and province, 409 `CONFLICT` "PEC già registrata nel sistema" on `email` for a PEC already used as a username, 500 `DATA_PERSISTENCE_ERROR`, 503 `DATABASE_CONNECTION_ERROR` (issue #37) |
| `GET /api/region/municipalities` | region token | 200 `[{"id", "name", "province", "email"}]`, the municipalities of the region by name; no credentials (issue #37) |
| `PUT /api/region/municipalities/<id>` | `{"name", "province", "email"}`, region token, as `POST /api/region/municipalities`. Other keys are ignored | 200 `{"id", "name", "province", "email", "message": "Comune aggiornato con successo"}`; the PEC, in lower case, is also the new username of the municipality, whose password does not change. 403 `FORBIDDEN` "Comune non disponibile per la tua Regione" for a municipality of another region or an unknown id, checked first; 400 `INVALID_DATA` with `fields` (4.2), 409 `CONFLICT` "Comune già registrato nel sistema" on `name` and `province`, 409 `CONFLICT` "PEC già registrata nel sistema" on `email` (the municipality's own values are not a conflict), 500 `DATA_PERSISTENCE_ERROR`, 503 `DATABASE_CONNECTION_ERROR` (issue #74) |
| `GET /api/municipality/campaigns` | municipality token | 200 `[{"id", "name", "openingDate", "closingDate", "minEnrollments", "status", "packages"}]`, latest opening date first; `packages` holds the names of the admitted packages. The statuses are brought up to date first (2.2, issue #14); if that update fails, it is logged and the list is still returned |
| `GET /api/municipality/campaigns/<id>/enrollments` | municipality token; no body | 200 `[{"enrollmentDate", "status", "package", "address", "iseeBand"}]`, the latest first, every status (`ACTIVE`, `WITHDRAWN`); `package` is a name; `iseeBand` null when the citizen did not give it; `address` `""` for an enrollment without an energy sheet; no names or e-mails. 403 `FORBIDDEN` "Campagna non disponibile per il tuo Comune" for a campaign that does not exist or belongs to another municipality, 503 `DATABASE_CONNECTION_ERROR` (issue #40) |
| `GET /api/municipality/campaigns/<id>/map` | municipality token; no body | 200 `{"points": [{"latitude", "longitude", "package", "status"}], "withoutLocation"}`, every status (`ACTIVE`, `WITHDRAWN`), the latest first; `package` is the name, `status` the enum name; only the coordinates saved in the database: the endpoint does not call the map service. `withoutLocation` counts the enrollments whose property has no coordinates or that have no energy sheet. No names, e-mails, addresses or ISEE bands. 403 `FORBIDDEN` "Campagna non disponibile per il tuo Comune", 503 `DATABASE_CONNECTION_ERROR` (issue #43) |
| `GET /api/municipality/campaigns/<id>/statistics` | municipality token; no body | 200 `{"byStatus": {"ACTIVE": <n>, "WITHDRAWN": <n>}, "byPackage": {"<package name>": <n>}, "lowIseeShare": <number>, "activeEnrollments": <n>, "minEnrollments": <n>, "thresholdReached": <bool>}`: `byStatus` counts the enrollments of any status and lists every status; `byPackage` counts only the active enrollments and lists every package admitted by the campaign, then any other package of an active enrollment; 0 when there is nothing to count. `lowIseeShare` is the share, 0 to 1 with two decimals, of the active enrollments whose citizen is in the low ISEE band (a citizen without a band is not low), 0 without active enrollments; `activeEnrollments` equals `byStatus.ACTIVE`; `minEnrollments` is the minimum of the campaign; `thresholdReached` is true when `activeEnrollments` is at least `minEnrollments`. The inner keys are status and package names, not converted (3.2). 403 `FORBIDDEN` "Campagna non disponibile per il tuo Comune", 503 `DATABASE_CONNECTION_ERROR` (issues #41 and #42) |
| `GET /api/municipality/campaigns/<id>/lots` | municipality token; no body | 200 `{"campaign": {"id", "name", "status", "closingDate"}, "lots": [lot], "enrollments": [{"id", "enrollmentDate", "packageId", "package", "address", "lotId", "latitude", "longitude", "systemSize"}]}`. A lot is `{"id", "name", "memberCount", "totalPowerKwp", "latitude", "longitude", "status", "offersClosingDate", "packages": [{"id", "name"}], "hasOffers", "enrollmentIds"}`, in the order the lots were formed; `hasOffers` counts withdrawn offers too. Only the active enrollments, without names, e-mails or ISEE bands; `lotId` null for an enrollment in no lot, the coordinates and `systemSize` null without an energy sheet. 403 `FORBIDDEN` "Campagna non disponibile per il tuo Comune", 503 `DATABASE_CONNECTION_ERROR` (issue #46) |
| `POST /api/municipality/campaigns/<id>/lots` | `{"name", "enrollmentIds", "offersClosingDate"}`, municipality token; date `YYYY-MM-DD` after today. Other keys are ignored | 201 with the lot and `"message": "Lotto creato con successo"`. 400 `INVALID_DATA` with `fields` (4.2), 403 as `GET`, 409 `CONFLICT` for a cancelled campaign or an enrollment already in a lot, 500 `DATA_PERSISTENCE_ERROR`, 503 `DATABASE_CONNECTION_ERROR` (issue #46) |
| `PUT /api/municipality/lots/<id>` | `{"enrollmentIds", "offersClosingDate"}`, municipality token; the name does not change, other keys are ignored | 200 with the lot computed again and `"message": "Lotto aggiornato con successo"`; the enrollments left out are in no lot again. 400 as `POST`, 403 `FORBIDDEN` "Lotto non disponibile per il tuo Comune" for a lot that does not exist or is of another municipality, 409 `CONFLICT` for a closed lot, a lot with offers or an enrollment in another lot (issue #46) |
| `DELETE /api/municipality/lots/<id>` | municipality token | 204 with no body; the enrollments of the lot are in no lot again. 403 and 409 as `PUT` (issue #46) |
| `GET /api/citizen/properties` | citizen token | 200 with an array of `{"id", "address", "municipalityId", "roofType", "roofOrientation", "availableArea", "contractedPower", "annualConsumption", "latitude", "longitude"}` (`municipalityId` null for a property saved before PR #59), only the citizen's own, in the order they were added; data not filled in are null (issue #15) |
| `POST /api/citizen/properties` | `{"address", "municipalityId", "roofType", "roofOrientation", "availableArea", "contractedPower"}`, citizen token; only `address` and `municipalityId` required | 201 with the saved property, as one item of `GET /properties`, with the coordinates of the address. 400 `INVALID_DATA` with the invalid `fields` (`municipalityId` also for a municipality that does not exist; "Indirizzo non trovato" on `address`), 503 `EXTERNAL_SERVICE_ERROR` when the map service does not answer; nothing is saved on an error (issue #15) |
| `PUT /api/citizen/properties/<id>` | as `POST /properties`; the data replace the saved ones (a missing key clears that datum), `annualConsumption` is not changed | 200 with the saved property. 400 and 503 as `POST`, 403 for a property of another citizen, 404 for an unknown id; nothing is changed on an error (issue #15) |
| `PUT /api/citizen/properties/<id>/consumption` | `{"annualConsumption"}`, citizen token | 200 with the property, as in `GET /api/citizen/properties`. 400 on `annualConsumption` unless it is a number > 0 and <= 100,000 kWh; 403 for a property of another citizen; 404 for an unknown id (issue #16) |
| `GET /api/citizen/properties/<id>/energy-sheet/summary` | citizen token | 200 `{"propertyData": {"id", "address", "roofType", "roofOrientation", "availableArea", "contractedPower", "annualConsumption"}}` when the data are complete (UC_GCI_15, step 2). 400 `INVALID_DATA` "Dati dell'immobile incompleti: completali prima di generare la scheda" with the missing data in `fields` (flow 2.a1); 403 for a property of another citizen; 404 for an unknown id (issue #48) |
| `POST /api/citizen/properties/<id>/energy-sheet` | citizen token; the body is ignored, the data are read again from the database | 201 `{"energySheetId", "message": "Scheda energetica salvata con successo"}`: a new sheet of the property and the citizen, dated today, with `systemSize` from the calculation of RF_GCI_7 and `batteryBenefit`, `incentives`, `recZone` null. 400 as the summary (also data the calculation does not accept, for example a property without coordinates); 403; 404; 500 `DATA_PERSISTENCE_ERROR` "Errore di sistema, riprovare più tardi" (flow 4.b1); 503 when PVGIS does not answer. Nothing is saved on an error (UC_GCI_15, issue #48) |
| `GET /api/citizen/energy-sheets/<id>` | citizen token | 200 `{"id", "generationDate", "systemSize", "batteryBenefit", "incentives", "recZone", "propertyId", "address"}`; the empty data are null. 403 for a sheet of another citizen, 404 for an unknown id (issue #48) |
| `GET /api/citizen/properties/<id>/plant` | citizen token | 200 `{"systemSize", "annualYield", "estimatedProduction", "limitedBy", "note"}`: kWp, kWh per kWp per year, kWh per year, `"consumption"` or `"roof"`, the note or null. 400 with the missing property data in `fields`; 403 for a property of another citizen; 404 for an unknown id; 503 when PVGIS does not answer (issue #51) |
| `DELETE /api/citizen/properties/<id>` | citizen token | 204 with no body. 403 for a property of another citizen (nothing is deleted), 404 for an unknown id, 500 `DATA_PERSISTENCE_ERROR` when energy sheets were generated from the property (issue #15) |
| `GET /api/citizen/municipalities` | citizen token | 200 `[{"id", "name", "province"}]`, every municipality by name, for the "Comune" list of a property (issue #15) |
| `GET /api/citizen/campaigns` | citizen token | 200 `[{"id", "name", "municipalityId", "municipality", "province", "openingDate", "closingDate", "minEnrollments", "enrollmentCount", "status", "packages": [{"id", "name", "description"}]}]`: the open campaigns of the municipalities where the citizen owns a property (PMs, 02/12/2026), by closing date and then name; `enrollmentCount` counts the active enrollments; empty for a citizen without properties. The statuses are brought up to date first. 503 `DATABASE_CONNECTION_ERROR` (issue #39) |
| `GET /api/citizen/campaigns/<id>` | citizen token | 200, one campaign as in the list. 403 `FORBIDDEN` "Campagna non disponibile nei tuoi Comuni" for a campaign that does not exist or is of another municipality, and "Campagna non disponibile: non è aperta, tornare all'elenco" for a scheduled or cancelled one; a closed campaign is shown, as for the installers (issue #39) |
| `POST /api/citizen/enrollments` | `{"campaignId", "packageId", "energySheetId"}`, positive integers, citizen token. Other keys are ignored: the citizen is the one of the token | 201 `{"enrollmentId", "enrollmentCount", "message": "Adesione registrata con successo"}`, `enrollmentCount` with the new enrollment. 400 `INVALID_DATA` with `fields`, 403 `FORBIDDEN` as above, 409 `CONFLICT` (4.2), 500 `DATA_PERSISTENCE_ERROR`, 503 `DATABASE_CONNECTION_ERROR` (issue #39) |
| `GET /api/citizen/enrollments` | citizen token | 200 `[{"id", "enrollmentDate", "status", "campaignId", "campaign", "packageId", "package", "energySheetId"}]`, the latest first; `campaign` and `package` are names (issue #39) |
| `GET /api/citizen/energy-sheets` | citizen token | 200 `[{"id", "generationDate", "systemSize", "recZone", "propertyId", "address", "annualConsumption", "municipalityId", "municipality", "province"}]`, the latest first; the municipality keys are null for a property without a municipality (issue #39) |

| `GET /api/installer/profile` | installer token | 200 `{"companyName", "operatingArea"}`, shown under the title of the campaigns (issue #45) |
| `GET /api/installer/campaigns?geoFilter=` | installer token; `geoFilter` optional | 200 `[{"id", "name", "municipality", "province", "closingDate", "status", "lotCount"}]`: the open campaigns of the municipalities of the installer's region in its operating area, by closing date and then name; `lotCount` counts every lot, open or closed. `geoFilter` (case and extra spaces ignored) is a province («Napoli», «Provincia di Napoli»), the region («Campania», «Regione Campania») or one of the 550 municipalities of Campania in the ISTAT list (`services/installer/campania_municipalities.py`), with or without an account in BrightSide; case, accents, the kind of apostrophe and repeated spaces are ignored, also against the name saved for the municipality; missing or empty for the whole area. A name that is both a province and a municipality («Salerno») is the province. The statuses are brought up to date first, as for `GET /api/municipality/campaigns`. 400 `INVALID_DATA` on `geoFilter` (4.2), 503 `DATABASE_CONNECTION_ERROR` (issue #45) |
| `GET /api/installer/campaigns/<id>/lots` | installer token | 200 `{"campaign": {"id", "name", "municipality", "province", "closingDate", "status"}, "lots": [{"id", "name", "memberCount", "totalPowerKwp", "latitude", "longitude", "status", "offersClosingDate", "packages": [{"name", "count"}]}]}`, the lots in the order they were formed; `count` is the number of active enrollments of the lot with that package. The coordinates are those saved in the database: the endpoint does not call the map service, whose tiles the web app downloads (SDD 3.3). The statuses are brought up to date first. 403 `FORBIDDEN` "Campagna non disponibile nella tua area operativa" for a campaign that does not exist or is outside the area (its municipality must be in the installer's region and area, as in the list), and "Campagna non disponibile: non è aperta, tornare all'elenco" for a scheduled or cancelled one; a closed campaign is shown, because it may close while the installer reads the list. 503 `DATABASE_CONNECTION_ERROR` (issue #45) |
| `GET /api/installer/lots/<id>/offer` | installer token | 200 `{"lot": {"id", "name", "campaign", "municipality", "memberCount", "totalPowerKwp", "packages", "offersClosingDate"}, "alreadySubmitted", "offer", "message"}`: `packages` holds the names of the packages of the lot. With a submitted offer of the installer (UC_GI_2 2.a1) `offer` is `{"id", "lotId", "pricePerKwp", "warrantyYears", "installationDays", "status"}` and `message` the text of 4.2; otherwise null. 403 `FORBIDDEN` "Lotto non disponibile nella tua area operativa" for a lot that does not exist or is outside the area; 409 `CONFLICT` for a closed lot or a passed deadline (2.b1) (issue #47) |
| `POST /api/installer/lots/<id>/offer` | `{"pricePerKwp", "warrantyYears", "installationDays"}`, installer token | 201 `{"offer", "message": "Offerta presentata con successo"}`. 400 `INVALID_DATA` with every wrong field (4.a1); 403 as above; 409 `CONFLICT` for a closed lot, a passed deadline (4.b1) or an offer already submitted (2.a1); 500 `PERSISTENCE_ERROR` (7.a1). A withdrawn offer is submitted again with the same id (issue #47) |
| `PUT /api/installer/lots/<id>/offer` | as `POST`, installer token | 200 `{"offer", "message": "Offerta modificata con successo"}`; errors as `POST`, and 409 "Non hai un'offerta presentata per questo lotto" without a submitted offer (RF_GI_2, issue #47) |
| `DELETE /api/installer/lots/<id>/offer` | installer token | 200 `{"offer", "message": "Offerta ritirata con successo"}`, the offer with status `WITHDRAWN`; 403 and 409 as `PUT` (RF_GI_2, issue #47) |

The offers are returned only to the installer who made them: no endpoint of the citizens or the municipalities returns them (issue #47).

`role` is the name of the `Role` enum (2.2). `userId` is the id of the user's `Citizen`, `Municipality`, `Installer` or `Region`, and null for the admin, who has no profile.

### 3.2 JSON format

Fixed (issue #12): JSON keys are in `camelCase`, as in Dart (`openingDate`, `userId`). The Flask controllers convert them from and to the `snake_case` names of Python. A success response is the object itself, with no envelope, and a list is a JSON array. Enum values are the member names (`"OPEN"`). Map keys taken from the data, such as enum names or package names (`byStatus` and `byPackage`, issue #41), are not converted to camelCase.

### 3.3 Dates

Fixed (issue #12): ISO 8601. A date is `YYYY-MM-DD` (`2026-11-01`). A date-time is in UTC with a final `Z` (`2026-11-01T09:30:00Z`). The clients show both in the Europe/Rome time zone.

Fixed (issue #14): "today" in the rules of the use cases (an opening date not in the past, the status of a campaign) is the date in Europe/Rome, also on Render, whose clock is in UTC: `services/municipality/clock.py`, `today_in_rome()`, with `zoneinfo` and the `tzdata` package (6). The clients show dates as `GG/MM/AAAA`.

### 3.4 Access token

Fixed (issue #6): the client sends the token in the header `Authorization: Bearer <token>`. `ApiClient` in `brightside_core` (5.1) adds it to every request once `token` is set, and `Session` keeps the token and the role on the device.

Fixed (issue #12):

- The token is signed with `SECRET_KEY` by `itsdangerous` (`URLSafeSerializer`, installed with Flask). It contains `credentialsId`, `role`, `userId`, the expiry `exp` and a random `jti`, so that two logins give two different tokens. It is not encrypted: it holds no password and no personal data.
- It is valid for 30 days. A token that is malformed, signed with another key or expired gets 401 (`UnauthorizedError`). An expired one gets the message "Sessione scaduta, effettuare di nuovo l'accesso".
- Logout puts the token in a deny list in memory until the token would expire. The other tokens of the same user stay valid.
- `active` is checked at login only. A disabled account keeps its tokens until they expire.
- Known limit, accepted for the university demo: the deny list is empty again after every restart. On the free plan of Render this happens after every deploy and after 15 minutes without requests, so a logged-out token can work again.
- In the endpoints, `@login_required` reads the token and stores `{"credentials_id", "role", "user_id"}` in `flask.g.user`. `@role_required(Role.MUNICIPALITY, ...)` also checks the role and raises `ForbiddenError` (403) for another one (`controllers/auth.py`).

### 3.5 Public routes and role checks

Fixed (issue #34, `RNF_AF_2`):

- The public routes, called with no token, are only `GET /api/health`, `POST /api/user/login` and `POST /api/citizen/registration`.
- Every other route has `@role_required(...)` with the roles that may call it, or `@login_required` for `POST /api/user/logout` and `GET /api/user/me`, which every role may call. No token, or a token that is not valid, gets 401 `UNAUTHORIZED`; a token of another role gets 403 `FORBIDDEN` "Operazione non consentita" (4.1).
- The ownership checks (a campaign, property or lot of someone else) are in the services, not in the decorators: they answer 403 `FORBIDDEN` with their own message (4.2), except the property checks of RF_GCI_1, RF_GCI_2 and UC_GCI_15 (a property, its yearly consumption and its energy sheets, issue #48), which use the default message "Operazione non consentita", or 404 `NOT_FOUND` for an unknown property (3.1).
- `tests/controllers/test_permissions.py` calls every route of `app.url_map` with no token and with a token of each role, and fails for a route that is not in its tables. A pull request that adds a route adds its row to `ROUTES` (the roles allowed, or `PUBLIC`), and, when the path has an id, its row to `OWNERSHIP` (an account and a resource of someone else, which must get 403).
- The routes of the admin on a region (`PUT /api/admin/regions/<id>`, `POST /api/admin/regions/<id>/credentials`, issue #38) have no ownership check: the admin may change every region. Their `OWNERSHIP` rows use the account of a region on its own region, which gets the role 403 "Operazione non consentita".
- The routes of the region on one of its municipalities (`PUT /api/region/municipalities/<id>`, issue #74) check in `RegionController` that the municipality is of the region of the token. Their `OWNERSHIP` rows use "Regione Campania" on a municipality of a second region, "Regione Lazio", which `_municipality_of_another_region` adds to the test database only (the seed has one region), and expect 403 "Comune non disponibile per la tua Regione".

---

## 4. Errors

Fixed: every failure is shown to the user with an error message (`RNF_AF_3`, `RNF_US_1`). Messages are in Italian because the user reads them (`AGENTS.md`). Error codes and JSON keys are in English.

### 4.1 JSON format

Fixed (issue #4). Every error response has this body, whatever the HTTP code:

```json
{"error": {"code": "INVALID_DATA", "message": "Dati non validi, controllare i campi evidenziati", "fields": ["name", "openingDate"]}}
```

- `code`: an English `UPPER_CASE` code, stable, that the clients can test.
- `message`: the Italian text shown to the user.
- `fields`: the names of the invalid request fields (JSON keys), so that the forms can highlight them (UC_GCO_1, UC_GR_4, UC_GI_2). An empty list when the error is not about fields.

Services raise a subclass of `BrightSideError` (`errors.py`), which has `status`, `code`, `message` and `fields`. The message and the fields can be passed when raising; otherwise the defaults below apply. `register_error_handlers(app)` turns each exception into the body above.

| Exception | HTTP | `code` | Default message |
|---|---|---|---|
| `InvalidDataError` | 400 | `INVALID_DATA` | "Dati non validi, controllare i campi evidenziati" |
| `InconsistentDatesError` | 400 | `INCONSISTENT_DATES` | "Le date inserite non sono coerenti" |
| `UnauthorizedError` | 401 | `UNAUTHORIZED` | "Autenticazione richiesta". Login with an unknown username or a wrong password: "Credenziali non valide", the same for both (issue #12) |
| `ForbiddenError` | 403 | `FORBIDDEN` | "Operazione non consentita". Login of a disabled account: "Account disabilitato" (issue #12) |
| `ConflictError` | 409 | `CONFLICT` | "Dati già presenti nel sistema". Registration with an e-mail already used: "Indirizzo e-mail già registrato" (issue #13). Installer whose PEC is already a username: "PEC aziendale già registrata nel sistema" (issue #35). Region whose e-mail is already used: "Indirizzo e-mail già registrato" (issue #36). Municipality with the same name and province: "Comune già registrato nel sistema"; municipality whose PEC is already a username: "PEC già registrata nel sistema" (issue #37). Lots of RF_GCO_6: 4.2 (issue #46) |
| `NotFoundError` | 404 | `NOT_FOUND` | "Risorsa non trovata" (issue #15) |
| `DataPersistenceError` | 500 | `DATA_PERSISTENCE_ERROR` | "Errore di sistema, riprovare più tardi" |
| `UngroundedAnswerError` | 502 | `UNGROUNDED_ANSWER` | "Informazione non disponibile, contattare gli uffici competenti" |
| `DatabaseConnectionError` | 503 | `DATABASE_CONNECTION_ERROR` | "Impossibile connettersi al database, riprovare più tardi" |
| `ExternalServiceError(service, message=None)` | 503 | `EXTERNAL_SERVICE_ERROR` | "Servizio esterno non disponibile, riprovare più tardi". `service` names the connector (`"pvgis"`, `"maps"`, ...) for the logs and is not sent to the client. Each connector passes its own message: PVGIS "Il servizio di calcolo non risponde, riprovare più tardi" (issue #19), maps "Impossibile connettersi al Servizio Mappe, riprovare più tardi" (RAD, UC_GI_1 4.b1) |
| HTTP error from Flask (unknown URL, wrong method, ...) | its own | `NOT_FOUND`, `METHOD_NOT_ALLOWED`, ... (Werkzeug name in `UPPER_CASE`) | Italian text per code, in `errors.py` |
| any other exception | 500 | `INTERNAL_ERROR` | "Errore di sistema, riprovare più tardi"; logged with the stack trace, which never reaches the response |

The exceptions are the error outcomes of the sequence diagrams (2.5). A use case passes its own message when the RAD gives one (4.2).

On the clients, `ApiClient` (5.1) turns every error body into `ApiException(code, message, fields)`. Two codes come from the client itself, not from the backend:

| Case | `code` | Message |
|---|---|---|
| No response from the server (no connection, or no answer within 30 s, `RNF_PE_1`) | `NETWORK_ERROR` | "Impossibile contattare il server, riprovare più tardi" |
| Error response without a valid error body | `INTERNAL_ERROR` | "Errore di sistema, riprovare più tardi" |

> TODO (team members): confirm the default messages of `InvalidDataError`, `InconsistentDatesError`, `UngroundedAnswerError` and `ExternalServiceError` (the RAD gives no wording), and the PVGIS message for coordinates outside its coverage (`InvalidDataError` on `latitude` and `longitude`, issue #19: "Posizione non coperta dal servizio di calcolo, controllare l'indirizzo dell'immobile") and for unknown roof values ("Orientamento del tetto non valido", "Tipologia del tetto non valida"), the map service message for an address with no match (issue #11: "Indirizzo non trovato"), and the exception still needed for 404, and whether the offer already submitted uses `ConflictError` (409, issue #13). The duplicate VAT number of UC_GR_4 is an `InvalidDataError` (400), as in the test plan (TC_GR_4_5, issue #35).
> TODO (team members): confirm the default messages of `InvalidDataError`, `InconsistentDatesError`, `UngroundedAnswerError` and `ExternalServiceError` (the RAD gives no wording), and the PVGIS message for coordinates outside its coverage (`InvalidDataError` on `latitude` and `longitude`, issue #19: "Posizione non coperta dal servizio di calcolo, controllare l'indirizzo dell'immobile") and for unknown roof values ("Orientamento del tetto non valido", "Tipologia del tetto non valida"), the map service message for an address with no match (issue #11: "Indirizzo non trovato"), and whether the duplicate VAT number and the offer already submitted use `ConflictError` (409, issue #13).

### 4.2 HTTP codes and messages from the use cases (RAD 3.4.2)

Text in quotes is the exact wording in the RAD. "TODO wording" means the RAD describes the message but gives no text.

| Use case · flow | Case | HTTP | Message (Italian) |
|---|---|---|---|
| UC_GI_1 · 1.a2 | Geographic filter that names no province and no municipality of Campania (ISTAT list) | 400 (`InvalidDataError` on `geoFilter`) | "Filtro non valido: «…» non è una Provincia o un Comune della Campania. Modificare o rimuovere il filtro." (issue #45; RAD wording TODO) |
| UC_GI_1 · 1.a2 | Geographic filter outside the operating area | 400 (`InvalidDataError` on `geoFilter`) | "Il territorio «…» è esterno alla tua area operativa (Provincia di Napoli). Modificare o rimuovere il filtro." The area is "Provincia di …" or "Regione Campania" (issue #45; RAD wording TODO) |
| UC_GI_1 · 2.a1 | No active campaign | 200, empty list | Shown by the web app: "Non risultano campagne aperte per il filtro geografico «…». Modificare o rimuovere il filtro." with a filter, "Non risultano campagne aperte nella tua area operativa." without (issue #45; RAD wording TODO) |
| UC_GI_1 · 4.a1 | Campaign without lots | 200, empty `lots` | Shown by the web app: "L'elenco dei lotti non è disponibile per la campagna «…». Selezionare un'altra campagna." (issue #45; RAD wording TODO) |
| UC_GI_1 · 2.b1 | Database error | 503 (`DatabaseConnectionError`) | "Impossibile connettersi al database, riprovare più tardi" |
| UC_GI_1 · 4.b1 | Map service error | — (the web app cannot load the map tiles) | "Impossibile connettersi al Servizio Mappe, riprovare più tardi", in the map area of `LotDetailsView`; the lots stay on the page (issue #45). `ExternalServiceError` (4.1) when the backend calls the map service |
| UC_GI_1 · issue #45 | Lots of a campaign outside the operating area | 403 (`ForbiddenError`) | "Campagna non disponibile nella tua area operativa" |
| UC_GI_1 · issue #45 | Lots of a scheduled or cancelled campaign | 403 (`ForbiddenError`) | "Campagna non disponibile: non è aperta, tornare all'elenco" |
| RF_GCI_4 · issue #39 | Campaign that does not exist or is of a municipality where the citizen owns no property | 403 (`ForbiddenError`) | "Campagna non disponibile nei tuoi Comuni" |
| RF_GCI_4 · issue #39 | Details of a scheduled or cancelled campaign | 403 (`ForbiddenError`) | "Campagna non disponibile: non è aperta, tornare all'elenco" |
| RF_GCI_5 · issue #39 | Campaign not open (scheduled or closed) | 409 (`ConflictError`) | "La campagna non è aperta alle adesioni" |
| RF_GCI_5 · issue #39 | The energy sheet is already in an active enrollment of the campaign | 409 (`ConflictError` on `energySheetId`) | "Hai già aderito a questa campagna con questa scheda energetica" |
| RF_GCI_5 · issue #39 | Package not admitted by the campaign | 400 (`InvalidDataError` on `packageId`) | "Pacchetto non ammesso dalla campagna, selezionarne uno tra quelli elencati" |
| RF_GCI_5 · issue #39 | Energy sheet that does not exist or is of another citizen | 400 (`InvalidDataError` on `energySheetId`) | "Scheda energetica non valida, selezionarne una tra le tue" |
| RF_GCI_5 · issue #39 | Energy sheet of a property outside the municipality of the campaign | 400 (`InvalidDataError` on `energySheetId`) | "La scheda energetica deve riguardare un immobile nel Comune della campagna" |
| RF_GCI_5 · issue #39 | Missing id, or not a positive integer | 400 (`InvalidDataError`) | `packageId`: "Selezionare un pacchetto"; `energySheetId`: "Selezionare una scheda energetica"; both: "Selezionare un pacchetto e una scheda energetica"; `campaignId`: "Campagna non valida, tornare all'elenco"; any other mix: the default message |
| RF_GCO_4 · issue #40 | Enrollments of a campaign that does not exist or belongs to another municipality | 403 (`ForbiddenError`) | "Campagna non disponibile per il tuo Comune" |
| RF_GCO_4 · issue #43 | Map of a campaign that does not exist or belongs to another municipality | 403 (`ForbiddenError`) | "Campagna non disponibile per il tuo Comune" |
| RF_GCO_4 · issue #41 | Statistics of a campaign that does not exist or belongs to another municipality | 403 (`ForbiddenError`) | "Campagna non disponibile per il tuo Comune" |
| RF_GCO_6 · issue #46 | Lots of a campaign that does not exist or belongs to another municipality | 403 (`ForbiddenError`) | "Campagna non disponibile per il tuo Comune" |
| RF_GCO_6 · issue #46 | Lot that does not exist or is of another municipality | 403 (`ForbiddenError`) | "Lotto non disponibile per il tuo Comune" (RAD wording TODO) |
| RF_GCO_6 · issue #46 | New lot in a cancelled campaign | 409 (`ConflictError`) | "Campagna annullata: non è possibile creare lotti" (RAD wording TODO) |
| RF_GCO_6 · issue #46 | Change or deletion of a closed lot | 409 (`ConflictError`) | "Lotto non modificabile: le offerte sono chiuse" (RAD wording TODO) |
| RF_GCO_6 · issue #46 | Change or deletion of a lot that has received an offer | 409 (`ConflictError`) | "Lotto non modificabile: ha già ricevuto offerte" (RAD wording TODO) |
| RF_GCO_6 · issue #46 | Enrollment already in another lot (also when another request took it first) | 409 (`ConflictError` on `enrollmentIds`) | "Adesione già inserita in un altro lotto" (RAD wording TODO) |
| RF_GCO_6 · issue #46 | Enrollment that does not exist or is of another campaign | 400 (`InvalidDataError` on `enrollmentIds`) | "Adesione non valida: selezionare le adesioni di questa campagna" (RAD wording TODO) |
| RF_GCO_6 · issue #46 | Withdrawn enrollment | 400 (`InvalidDataError` on `enrollmentIds`) | "Adesione ritirata: non può essere inserita in un lotto" (RAD wording TODO) |
| RF_GCO_6 · issue #46 | No chosen enrollment has the coordinates of its property | 400 (`InvalidDataError` on `enrollmentIds`) | "Nessuna delle adesioni selezionate ha la posizione dell'immobile: impossibile calcolare il centro del lotto" (RAD wording TODO) |
| RF_GCO_6 · issue #46 | Only one field missing or invalid | 400 (`InvalidDataError`) | `name`: "Inserire il nome del lotto", or "Il nome del lotto può avere al massimo 255 caratteri"; `enrollmentIds` (missing, empty, or not a list of integers > 0): "Selezionare almeno un'adesione da inserire nel lotto"; `offersClosingDate`: "Inserire una data valida per la scadenza delle offerte", or "La scadenza delle offerte deve essere successiva alla data odierna" (today too) (RAD wording TODO) |
| RF_GCO_6 · issue #46 | More than one field missing or invalid | 400 (`InvalidDataError`) | new lot: "Compilare tutti i campi obbligatori: nome del lotto, almeno un'adesione e una scadenza delle offerte futura."; change of a lot: "Compilare tutti i campi obbligatori: almeno un'adesione e una scadenza delle offerte futura." (RAD wording TODO) |
| RF_GCI_13 · issue #49 | First or last name missing or too long | 400 (`InvalidDataError` with `fields`) | "Dati non validi, controllare i campi evidenziati" (4.1) |
| RF_GCI_11 · issue #49 | Current password missing (the only invalid field) | 400 (`InvalidDataError` on `currentPassword`) | "Inserire la password attuale" |
| RF_GCI_11 · issue #49 | Wrong current password | 400 (`InvalidDataError` on `currentPassword`) | "La password attuale non è corretta" |
| RF_GCI_11 · issue #49 | New password that breaks the rule (the only invalid field) | 400 (`InvalidDataError` on `newPassword`) | "La password deve avere da 8 a 128 caratteri, con almeno una lettera e una cifra" |
| RF_GCI_11 · issue #49 | More than one field invalid, or an invalid e-mail | 400 (`InvalidDataError` with `fields`) | "Dati non validi, controllare i campi evidenziati" (4.1) |
| RF_GCI_11 · issue #49 | No new password and the same e-mail | 400 (`InvalidDataError` on `newPassword` and `newEmail`) | "Inserire una nuova email o una nuova password" |
| RF_GCI_11 · issue #49 | New e-mail used by another citizen or by any account | 409 (`ConflictError` on `newEmail`) | "Indirizzo e-mail già registrato" |
| UC_GCI_15 · 2.a1 | Incomplete property data | 400 (`InvalidDataError`, the missing data in `fields`, test plan TC_GCI_15_1–6) | "Dati dell'immobile incompleti: completali prima di generare la scheda"; the app lists the labels of the missing data ("Indirizzo", "Tipologia del tetto", "Orientamento del tetto", "Superficie disponibile", "Potenza impegnata", "Consumi annui") (issue #48; RAD wording TODO) |
| UC_GCI_15 · 4.b1 | Persistence error | 500 (`DataPersistenceError`, issue #48) | "Errore di sistema, riprovare più tardi" (SD_GCI_15) |
| UC_GCI_15 · issue #48 | Data refused by the calculation of the system at the generation: coordinates outside the PVGIS coverage (`latitude`, `longitude`), roof type or orientation not accepted | 400 (`InvalidDataError` of `PlantCalculationService` or `PvgisClient`, the refused data in `fields`) | the message of the calculation (for example "Dati non validi, controllare i campi evidenziati"). The app tells this 400 from the one of 2.a1 by the message: `INVALID_DATA` with `fields` and a message other than "Dati dell'immobile incompleti: completali prima di generare la scheda" (`EnergySheetGenerationView.isRefusedData`). `fields` alone cannot tell them apart, because the calculation can refuse `roofType`, a completeness field too |
| UC_GCI_15 · issue #48 | PVGIS does not answer while the size of the system is calculated | 503 (`ExternalServiceError`) | "Il servizio di calcolo non risponde, riprovare più tardi" (4.1); nothing is saved |
| UC_GCO_1 · 4.a2 | Opening date before today | 400 (`InconsistentDatesError`, both dates in `fields`) | "Date di validità non coerenti. La Data di Apertura non può precedere la data odierna." (issue #14, in the style of the web UI spec) |
| UC_GCO_1 · 4.a2 | Closing date before the opening date | 400 (`InconsistentDatesError`, both dates in `fields`) | "Date di validità non coerenti. La Data di Chiusura non può precedere la Data di Apertura." (web UI spec, page 4) |
| UC_GCO_1 · 4.b2 | More than one field missing or invalid | 400 (`InvalidDataError`) | "Compilare tutti i campi obbligatori, inserire una soglia > 0 e selezionare almeno un pacchetto." (web UI spec, page 5) |
| UC_GCO_1 · 4.b2 | Only one field missing or invalid (issue #14) | 400 (`InvalidDataError`) | `name`: "Inserire il nome della campagna", or "Il nome della campagna può avere al massimo 255 caratteri" (TC_GCO_1_13); `openingDate`: "Inserire una data di apertura valida"; `closingDate`: "Inserire una data di chiusura valida"; `minEnrollments`: "Inserire la soglia minima di adesioni come numero intero", or "La soglia minima di adesioni deve essere maggiore di zero", or "La soglia minima di adesioni può essere al massimo 2147483647" (largest PostgreSQL `INTEGER`); `packageIds`: "Selezionare almeno un pacchetto ammesso", or "Pacchetto non valido, selezionare tra i pacchetti disponibili" (TC_GCO_1_9, also for repeated or non-integer ids) |
| UC_GCO_1 · 5.a2 | Database error | 500 (`DataPersistenceError`) | "Impossibile salvare la campagna a causa di un errore di sistema. Riprovare più tardi" (use case and test plan, chosen in issue #14 over the sequence diagram and the web UI spec, page 6, "…errore di connessione al database…") |
| UC_GR_4 · 4.a2 | VAT number already registered | 400 (`InvalidDataError` on `vatNumber`, test plan TC_GR_4_5) | "Attenzione: Partita IVA già registrata nel sistema" |
| UC_GR_4 · 4.b2 | More than one field missing or invalid (issue #35) | 400 (`InvalidDataError`) | "Compilare tutti i campi obbligatori: Partita IVA di 11 cifre e PEC aziendale con «@» e dominio." |
| UC_GR_4 · 4.b2 | Only one field missing or invalid (issue #35) | 400 (`InvalidDataError`) | `companyName`: "Inserire il nome dell'azienda", or "Il nome dell'azienda può avere al massimo 255 caratteri" (TC_GR_4_2); `vatNumber`: "Inserire la Partita IVA", or "La Partita IVA deve avere 11 cifre"; `certifiedEmail`: "Inserire la PEC aziendale", or "Inserire una PEC aziendale valida, con «@» e dominio", or "La PEC aziendale può avere al massimo 255 caratteri"; `contactPerson`: "Inserire il referente", or "Il referente può avere al massimo 255 caratteri"; `operatingArea`: "Selezionare l'area operativa" (also for a value outside 2.2) |
| UC_GR_4 · 4.b2 | PEC already used as a username (issue #35, not in the RAD) | 409 (`ConflictError` on `certifiedEmail`) | "PEC aziendale già registrata nel sistema" |
| UC_GR_4 · 4.c1 | Database error | 503 (`DatabaseConnectionError`) | "Impossibile connettersi al database, riprovare più tardi" |
| RF_GA_1 · issue #36 | Both fields missing or invalid | 400 (`InvalidDataError`) | "Compilare tutti i campi obbligatori: nome e indirizzo e-mail valido." |
| RF_GA_1 · issue #36 | Only one field missing or invalid | 400 (`InvalidDataError`) | `name`: "Inserire il nome della Regione", or "Il nome della Regione può avere al massimo 255 caratteri"; `email`: "Inserire l'indirizzo e-mail", or "Inserire un indirizzo e-mail valido, con «@» e dominio", or "L'indirizzo e-mail può avere al massimo 255 caratteri" |
| RF_GA_1 · issue #36 | E-mail already used by a region or by any account | 409 (`ConflictError` on `email`) | "Indirizzo e-mail già registrato" |
| RF_GA_1 · issue #36 | Database error | 503 (`DatabaseConnectionError`) | "Impossibile connettersi al database, riprovare più tardi" |
| RF_GA_2 · issue #38 | No region has the id of the path (checked before the fields) | 404 (`NotFoundError`) | "Regione non trovata" |
| RF_GA_2 · issue #38 | Fields missing or invalid | 400 (`InvalidDataError`) | the messages of RF_GA_1 above |
| RF_GA_2 · issue #38 | New e-mail already used by another region or by any account | 409 (`ConflictError` on `email`) | "Indirizzo e-mail già registrato" |
| RF_GA_2 · issue #38 | Database error | 503 (`DatabaseConnectionError`) or 500 (`DataPersistenceError`) | "Impossibile connettersi al database, riprovare più tardi" or "Errore di sistema, riprovare più tardi" |
| RF_GR_5 · issue #37 | More than one field missing or invalid | 400 (`InvalidDataError`) | "Compilare tutti i campi obbligatori: nome del Comune, provincia e PEC con «@» e dominio." |
| RF_GR_5 · issue #37 | Only one field missing or invalid | 400 (`InvalidDataError`) | `name`: "Inserire il nome del Comune", or "Il nome del Comune può avere al massimo 255 caratteri"; `province`: "Selezionare la provincia" (also for a code outside 2.2); `email`: "Inserire la PEC del Comune", or "Inserire una PEC valida, con «@» e dominio", or "La PEC del Comune può avere al massimo 255 caratteri" |
| RF_GR_5 · issue #37 | Municipality with the same name (ignoring case) and province | 409 (`ConflictError` on `name` and `province`) | "Comune già registrato nel sistema" |
| RF_GR_5 · issue #37 | PEC already used as a username | 409 (`ConflictError` on `email`) | "PEC già registrata nel sistema" |
| RF_GR_5 · issue #37 | Write refused by the database | 500 (`DataPersistenceError`) | "Errore di sistema, riprovare più tardi" |
| RF_GR_5 · issue #37 | Database error | 503 (`DatabaseConnectionError`) | "Impossibile connettersi al database, riprovare più tardi" |
| RF_GR_1 · issue #74 | Municipality that does not exist or is of another region (checked before the fields) | 403 (`ForbiddenError`) | "Comune non disponibile per la tua Regione" (RAD wording TODO) |
| RF_GR_1 · issue #74 | Fields missing or invalid | 400 (`InvalidDataError`) | the messages of RF_GR_5 above |
| RF_GR_1 · issue #74 | Another municipality with the same name (ignoring case) and province | 409 (`ConflictError` on `name` and `province`) | "Comune già registrato nel sistema" |
| RF_GR_1 · issue #74 | New PEC already used as a username | 409 (`ConflictError` on `email`) | "PEC già registrata nel sistema" |
| RF_GR_1 · issue #74 | Database error | 503 (`DatabaseConnectionError`) or 500 (`DataPersistenceError`) | "Impossibile connettersi al database, riprovare più tardi" or "Errore di sistema, riprovare più tardi" |
| UC_AI_1 · 4.a1 | Invalid question (empty, over 1,000 characters, offensive, or trying to change the assistant's behaviour) | TODO | TODO wording |
| UC_AI_1 · 4.b1 | Out of scope | TODO | TODO wording (lists the topics covered) |
| UC_AI_1 · 4.c1 | No relevant content | TODO | TODO wording (with office contacts) |
| UC_AI_1 · 4.d1 | LLM unavailable or no answer after 10 s | TODO | TODO wording (followed by the static FAQ) |
| UC_GI_2 · 2.a1 | Offer already submitted | 200 on `GET` (`alreadySubmitted`), 409 (`ConflictError`) on `POST` (issue #47) | "Hai già presentato un'offerta per questo lotto. Puoi modificarla o ritirarla fino alla chiusura" |
| UC_GI_2 · 4.a2 | Fields empty, not numeric, or ≤ 0 | 400 (`InvalidDataError`, issue #47) | "Dati non validi, controllare i campi evidenziati" (4.1), under each wrong field (RAD wording TODO) |
| UC_GI_2 · 2.b1, 4.b1 | Offer deadline passed | 409 (`ConflictError`, issue #47) | "Il termine per la presentazione delle offerte è scaduto" |
| UC_GI_2 · 7.a1 | Save error | 500 (`DataPersistenceError`, issue #47) | "Impossibile salvare l'offerta, riprovare più tardi" |
| UC_GI_2 · issue #47 | Lot that does not exist or is outside the operating area | 403 (`ForbiddenError`) | "Lotto non disponibile nella tua area operativa" |
| RF_GI_2 · issue #47 | Change or withdrawal without a submitted offer | 409 (`ConflictError`) | "Non hai un'offerta presentata per questo lotto" |

Success messages: "Campagna creata con successo" (UC_GCO_1), "Scheda energetica salvata con successo" (UC_GCI_15), "Azienda registrata con successo" (UC_GR_4), "Regione registrata con successo" (RF_GA_1, issue #36), "Regione aggiornata con successo" and "Nuove credenziali generate con successo" (RF_GA_2, issue #38), "Comune registrato con successo" (RF_GR_5, issue #37), "Comune aggiornato con successo" (RF_GR_1, issue #74), "Offerta presentata con successo" (UC_GI_2), "Offerta modificata con successo" and "Offerta ritirata con successo" (RF_GI_2, issue #47), "Adesione registrata con successo" (RF_GCI_5, issue #39), "Lotto creato con successo" and "Lotto aggiornato con successo" (RF_GCO_6, issue #46), "Lotto eliminato con successo" (RF_GCO_6, issue #46; written by the web app, because `DELETE /api/municipality/lots/<id>` answers 204 with no body), "Dati dell'immobile salvati con successo" and "Dati dell'immobile aggiornati con successo" (SC_GCI_1), "Dati personali aggiornati con successo" (RF_GCI_13, issue #49), "Credenziali aggiornate con successo" (RF_GCI_11, issue #49).

---

## 5. Flutter

`src/app/` is the citizens' Android app. `src/webapp/` is the web app for municipalities, installers, regions and admins (`MAP.md`).

### 5.1 Code shared between the app and the web app

Data models, the API client, login and the map are shared (SDD 3.1, 3.3.3.1).

Fixed (issue #6): the shared code is the local Flutter package `brightside_core` in `src/shared/`. The app and the web app depend on it with `brightside_core: {path: ../shared}` and import `package:brightside_core/brightside_core.dart`.

| File | Content |
|---|---|
| `lib/api/api_client.dart` | `ApiClient({required String baseUrl, http.Client? client})`: `get(path)`, `post(path, body)`, `put(path, body)`, `delete(path)`, all returning the decoded JSON; `token` for the `Authorization` header (3.4). Issue #34: `forbiddenCode` (`FORBIDDEN`, next to `unauthorizedCode`) and `onError` (`void Function(ApiException)?`, null by default), called with every `ApiException` just before it is thrown, so that a client can handle an error once for every page; the app does not set it |
| `lib/api/api_exception.dart` | `ApiException(code, message, fields)` (4.1) |
| `lib/auth/session.dart` | `Session`: `token`, `role`, `userId` (issue #12), `isLoggedIn`, `save()`, `load()`, `logout()`, kept with `shared_preferences` |
| `lib/user/user_gui.dart` | `UserGUI(ApiClient api, Session session)` (issue #12): `login(username, password)` calls `POST /api/user/login`, saves the session and returns the role; `logout()` calls `POST /api/user/logout` and clears the session, also when the server cannot be reached; `me()` calls `GET /api/user/me` and returns a `UserProfile` (`role`, `userId`, the citizen's `firstName`, `lastName`, `email`, `municipality`, `province`, and `fullName`, `initials`, `municipalityLabel`). `api` starts with the token of `session` |
| `lib/user/login_view.dart` | `LoginView({required Set<String> allowedRoles, required UserGUI userGui, required VoidCallback onLogin})` (issue #12): the labels "Email" and "Password" above their fields, an eye button that shows or hides the password, "Password dimenticata?" under the password field on the right, the "Accedi" button with a progress indicator while the request runs, the message of the API under the fields. Empty fields get "Campo obbligatorio" and send nothing. A role outside `allowedRoles` is logged out and gets "Questo account non può accedere a questa applicazione". "Password dimenticata?" and "Registrati" show "In arrivo" for now |
| `lib/user/goodbye_view.dart` | `GoodbyeView({required VoidCallback onLogin})` (issue #12): "Arrivederci!", "Ti sei disconnesso con successo. A presto!" and an "Accedi" button at the bottom centre |
| `lib/user/logout_button.dart` | `LogoutButton({required Future<void> Function() onLogout})` (issue #12): amber outline pill "Esci", disabled with a progress indicator while `onLogout` runs |
| `lib/theme/brightside_theme.dart` | Theme of the UI specs (issue #12, moved from `src/app/lib/theme.dart`): the colour constants, with the values of the THEME TOKENS of the PMs' mockups (`mobile_mockup.md`, the same palette as `webapp_mockup.md`; constants with no token keep their value), `brightSideError`, `BrightSideColors`, `buildBrightSideTheme()`, `buildBrightSideDarkTheme()` and `brightSideThemeFor(brightness)`. The logo images are in `assets/images/` of the package, so their paths start with `packages/brightside_core/` |
| `lib/widgets/map_widget.dart` | `MapWidget({required List<MapPoint> points, LatLng? center, double zoom = 11, http.Client? client})` and `MapPoint(latitude, longitude, label)` (issue #11; `client` downloads the tiles and is for the tests, as in `ApiClient`): OpenStreetMap tiles with `flutter_map`, the attribution "© OpenStreetMap contributors" always visible (5.4), one marker per point with its label as tooltip, centred on `center`, or on the mean of the points, or on Italy, and the message "Impossibile connettersi al Servizio Mappe, riprovare più tardi" when a tile cannot be loaded (an HTTP error counts even with an image body), until a tile loads again. `center`, `zoom` and the default centre set only the initial view. `LatLng` (`latlong2`) is exported by `brightside_core`. Issue #46 adds, without changing the existing behaviour: `MapPoint.color` (fill colour instead of gold or of the `muted` grey), `MapPoint.text` (one or two characters drawn inside the marker, such as a lot number, so that the colour is not the only cue) and `MapWidget.onPointTap` (`ValueChanged<int>?`, the index in `points` of the tapped marker; when it is set the tooltip opens on long press or hover instead of tap) |

> TODO (skeleton owners): data models, when they are written. CI checks the package in the `shared` job (5.5).

### 5.2 Screens

There is one view per RAD boundary object, named as in 2.4 and placed in its subsystem's folder (1.1).

Fixed for the app (issue #7): one folder per subsystem inside `lib/`, one file per view named after the view in snake case, for example `lib/citizen/my_properties_view.dart` (`MyPropertiesView`) and `lib/assistant/assistant_access_button.dart` (`AssistantAccessButton`). App-wide files stay in `lib/`: `main.dart` (the address of the REST API comes from `--dart-define=API_BASE_URL=...`, by default the Render backend; the same in the web app's `lib/app.dart`), `theme.dart` (it re-exports `lib/theme/brightside_theme.dart` of `brightside_core`, 5.1, issue #12: colours and shapes of the PMs' UI spec; the colours follow the THEME TOKENS of the PMs' mockups since issue #12: a light and a dark theme with the same layout, only the colours change, and the app follows the system setting; colours with no `ColorScheme` slot are in the `BrightSideColors` theme extension), `coming_soon.dart` (the "In arrivo" message of buttons whose feature is not ready), `routes.dart` (route names) and `home_shell.dart` (bottom navigation). Widgets shared by the views of one subsystem stay in its folder, for example `lib/citizen/empty_state_card.dart`. The logo images are in `src/shared/assets/images/` (moved there by issue #12): `brightside_logo.png` is the logo of the launcher icon, `brightside_logo_dark.png` the same logo with a white ribbon for the dark theme. Screens pushed on top of the home shell show `AssistantAccessButton` too (UC_AI_1).

Fixed for the app (issue #39): `CampaignDetailsView` and `EnrollmentView` are pushed on top of the home shell, with the title "Campagne Comunali" of the app mockup, the "Assistente" button and no bottom navigation; instead of the arrow of the app bar they have the "← …" link of the mockup (page 15). "Torna alle Campagne" and "Vai ai miei immobili" go back to the shell, and the list of the campaigns is read again whenever the citizen comes back to it, from the details or from another tab (`HomeShell` notifies `CampaignsView`, PR #64 review). The empty state keeps "Prepara la tua scheda energetica", which since issue #48 opens the "Immobili" tab, where the energy sheet of a property is generated (UC_GCI_15; the `Routes.myProperties` route when `CampaignsView` is not in the shell). A 401 clears the session and opens the login page with its message, as the "Profilo" page does (`openLoginAfterExpiry` in `campaigns_view.dart`). Dates are `GG/MM/AAAA` and numbers use the Italian separators (`formatDate`, `formatNumber` in `citizen_gui.dart`).

Fixed for the web app (issue #12): it has the themes of `brightside_core` and follows the system setting, like the app. `lib/shell/` holds the frame of the web UI spec (shared rules): `AppShell` (top bar with the logo, the page name as title and "Esci"; a rounded card with the role's menu and the page) and `EmptyPage` ("In arrivo", for the pages whose backend does not exist yet).

Fixed for the web app (issue #14): as in the app, one folder per subsystem inside `lib/` and one file per view named after the view, for example `lib/municipality/campaign_creation_form_view.dart` (`CampaignCreationFormView`). `Routes` (`lib/routes.dart`) builds the page of each route and passes it to `AppShell`; a route without a view shows `EmptyPage`. The municipality menu is "MENU COMUNE" with "Gestione Campagne" (`MunicipalityDashboardView`) and "Monitoraggio Adesioni" (`EnrollmentMonitoringView`, RF_GCO_4, issue #44); "Nuova campagna" (`CampaignCreationFormView`) is opened by "+Nuova Campagna" and keeps "Gestione Campagne" highlighted (web UI spec, pages 2 and 3). The Material texts, such as the date picker, are in Italian: `GlobalMaterialLocalizations.delegates` of `material_ui`. Known gap: the top bar shows the page name, not "Dashboard Gestione Comunale - Comune di …" and "Referente: …" of the web UI spec, because `GET /api/user/me` does not return them. Narrow windows (issue #14, `RNF_PA_2`, "una web app per tutti i dispositivi con un browser"): from 720 px the layout is the one of the web UI spec; below 720 px (`AppShell.compactWidth`) the menu leaves the card and opens from "☰" in the top bar (a `Drawer`), and the margins get smaller; the dashboard shows each campaign as a card when its page is narrower than 640 px, and the creation form puts the two dates one under the other below 560 px. The web UI spec has no phone layout: these sizes are ours. The table of the dashboard keeps the column proportions of the web UI spec and fills the width of the page; it scrolls sideways only when the page is narrower than its 952 px. "+Nuova Campagna" is a "+" icon followed by "Nuova Campagna", centred vertically. The browser tab icon (`web/favicon.png`) and the web app icons (`web/icons/`, `web/manifest.json`) use the light logo `brightside_logo.png`, instead of the Flutter ones.

Fixed for the web app (issue #35): the region menu is "MENU REGIONE" (UC_GR_4 mockup) with "Gestione Comuni" and "Gestione Installatori" (`InstallerManagementView`). "Registra installatore" (`InstallerRegistrationFormView`, `Routes.newInstaller`, `/region/new-installer`) is opened by "+ Registra installatore" and keeps "Gestione Installatori" highlighted, as "Nuova campagna" does. The registration outcome stays on the same page, in place of the form; "Torna all'elenco" and "Annulla" open the list again. The pages of the region are in `lib/region/`.

Fixed for the web app (issue #45): the installer menu is "MENU INSTALLATORE" with "Campagne" (`InstallerCampaignsView`). "Dettaglio lotti" (`LotDetailsView`, `Routes.lotDetails`, `/installer/lots`) is opened by "Visualizza lotti" with the campaign as the route argument and keeps "Campagne" highlighted; "← Torna alle campagne" goes back with the filter applied before (the route argument of `Routes.lotDetails` is `LotDetailsArguments`: the campaign and the filter). The filter is searched and quoted with single spaces, as the backend reads it. The map of the lots is `MapWidget` (5.4); below 900 px it goes under the list of the lots. A closed lot has a grey marker (`MapPoint.muted`, `MapWidget.mutedColor`) and "· Chiuso" in its label, because the colour alone is not enough; a legend under the map explains the two colours (PR #63 review). "Presenta offerta" of an open lot opens `OfferSubmissionFormView` in place of the list of the lots, on the same route; "← Torna ai lotti", "Annulla" and every save go back to the list, where a lot with an offer submitted from the page shows "✓ Offerta presentata" (issue #47). A closed lot has no "Presenta offerta". Under the title of "Campagne" a gold badge shows the operating area, with the labels of `OperatingAreas` ("Area operativa: Provincia di Napoli"). The pages of the installer are in `lib/installer/`.

Fixed for the web app (issue #46): "Gestione Lotti" (`LotManagementView`, `Routes.lotManagement`, `/municipality/lots`) is opened by "Gestisci lotti", an amber outlined button in the new "Lotti" column of the dashboard (at the bottom right of each card on a narrow page), with the `CampaignSummary` as the route argument; it keeps "Gestione Campagne" highlighted, and "← Torna alle campagne" opens the dashboard again. With the "Lotti" column the table of the dashboard is at least 1072 px wide instead of 952 px, and scrolls sideways below that. The page follows `LotDetailsView`: the lists and the form on the left, the map on the right; below 900 px the map goes under the lists. The enrollments are chosen with their checkboxes or by tapping their markers; tapping a member of another lot explains that it must leave that lot first. On the map each lot has a colour of a palette based on the Okabe–Ito palette (cycled after six lots) and its number inside the markers of its members, the lot centres have "C" and the number (a neutral outlined dot in the legend), free enrollments are grey and the chosen ones amber with "✓"; the label of each marker and the legend under the map say the same in text (accessibility: colour is never the only cue, as in #45). Where the form is not shown (a cancelled campaign, no lot being changed) a tap on a marker only shows its tooltip. The filters "Pacchetto" and "Lotto" apply to the lists and the map; the summary of the chosen enrollments counts those hidden by the filters. Every field is sent as typed, so that the backend reports the errors: field errors go under their fields (the one of the enrollments under the list title), a conflict without fields goes verbatim under "ATTENZIONE!" and in a SnackBar, and the lots are read again after any conflict; other errors stay under "ATTENZIONE!" with the values kept. A lot is changed in the same form, with its name read-only; an enrollment moves from a lot to another with two saves, as the form says. "Elimina" asks for a confirmation. A cancelled campaign shows "Campagna annullata: non è possibile creare lotti" instead of the form of a new lot.

Fixed for the web app (issue #36): the admin's only page is "Regione" (`RegionView`, `Routes.region`, `/admin/region`), which opens after the login. The list, the form and the credentials take turns on the same page, so there is no subpage; "Annulla" and "Torna all'elenco" show the list again, read again after a creation. The form follows the other forms of the web app (error once under "ATTENZIONE!", red border on the fields of `fields`, values kept), and the credentials use `RegistrationOutcomeView` of `lib/region/`. The pages of the admin are in `lib/admin/`.

Fixed for the web app (issue #38): each row of "Regione" has "Modifica" and "Nuove credenziali" in the column "Azioni"; the buttons wrap one under the other when the column is narrow (below 560 px). "Modifica" opens the same form, filled in, and "Salva modifiche" goes back to the list, read again, with the message in a SnackBar; its errors are shown as in the creation form. "Nuove credenziali" asks for a confirmation in a dialog ("Annulla", "Genera"); while the request runs the button of the row shows a progress indicator and every button of the rows is disabled; the credentials are shown once in `RegistrationOutcomeView`, an error in an error SnackBar (the list is read again for "Regione non trovata"). A 401 opens the login page, as in the other pages.

Fixed for the web app (issue #34, `RNF_AF_2`): `Routes.onGenerateRoute` is also a route guard. Without a session every page opens the login page; with a session, a page of another role (one of `Routes.pagesFor` of any role, but not of the session's role) opens the login page too, without logging out; an unknown path still opens the first page of the role. A 401 keeps its path through `onSessionExpired` of each page: the session is cleared (`UserGUI.logout()`), the login page opens with the message of the backend ("Sessione scaduta, effettuare di nuovo l'accesso" for an expired token) in an error SnackBar, and "back" does not return to the previous page. A 403 of another role is shown once for every page: `WebApp` keeps a `navigatorKey`, passed to `MaterialApp`, and sets `userGui.api.onError` to `Routes.onApiError`, which shows `Routes.forbiddenMessage` ("Operazione non consentita") with `showOutcome(..., isError: true)` while the session is logged in. The page still shows the error in its own place too, as for any other error. The 403s of the ownership checks have their own message (4.2), which the page shows, so they get no extra SnackBar; the SnackBar fires for any 403 whose message is exactly "Operazione non consentita", which in the backend is also the message of the property checks of RF_GCI_1 and RF_GCI_2 (3.5), but the citizen routes are used only by the Android app, which sets no `onError`. The pages are not changed.

Fixed for the web app (issue #37): "Gestione Comuni" (`Routes.municipalities`, `/region/municipalities`), the first page of the region after the login, shows `MunicipalityManagementView`. As in `RegionView`, the list, the form and the credentials take turns on the same page, so there is no subpage and "Gestione Comuni" stays highlighted; "Annulla" and "Torna all'elenco" show the list again, read again after a registration. The form follows the other forms of the web app (error once under "ATTENZIONE!", red border on the fields of `fields`, values kept; "Genera Credenziali" shows a progress indicator and the fields are disabled while the request runs). The province is chosen from a list of the five provinces of 2.2, shown as «Napoli (NA)».

Fixed for the web app (issue #74): each municipality of "Gestione Comuni" has "Modifica", in the column "Azioni" of the table; below 640 px (`MunicipalityManagementView.cardWidth`) the table becomes one card per municipality (name, province, PEC and "Modifica"). "Modifica" opens the same form filled in, with the title "Modifica account Comune" and "Salva modifiche"; it calls `RegionGUI.updateMunicipality(id, data)` (`MunicipalityData` → the message of the backend, `PUT /api/region/municipalities/<id>`). On success the page goes back to the list, read again, with the message in a SnackBar; a 401 opens the login page; any other error is shown as in the creation form (under "ATTENZIONE!", red border on the fields of `fields`, values kept). "Annulla" leaves the changes unsaved, and "+ Registra Comune" always opens an empty form. No new page: `lib/routes.dart` does not change.

### 5.3 `<Name>GUI` components

Each SDD GUI component is the Flutter code of one subsystem, under the subsystem's code name: `UserGUI` → `user`, `AdminGUI` → `admin`, `CitizenGUI` → `citizen`, `MunicipalityGUI` → `municipality`, `RegionGUI` → `region`, `InstallerGUI` → `installer`, `AssistantGUI` → `assistant`. The app contains `user`, `citizen` and `assistant`; the web app contains `user`, `admin`, `municipality`, `region` and `installer` (SDD 3.3.1).

Fixed (issue #12): `UserGUI` is also a class, in `brightside_core` (5.1), because both clients log in and out.

Fixed (issue #13): `CitizenGUI` is a class of the app, in `lib/citizen/citizen_gui.dart`: `register(firstName:, lastName:, email:, password:, iseeBand:)` and `updateIseeBand(band)`, on the `ApiClient` of `UserGUI`. `IseeBands` in the same file holds the labels of 2.2 and "Preferisco non indicarla". `LoginView` has an optional `onRegister`: the app opens `RegistrationView` with it; without it (web app) "Registrati" shows "In arrivo". Since issue #15 it also has `listProperties()`, `addProperty(data)` and `updateProperty(id, data)` (a `PropertyInput` in, the saved `PropertyData` back), `removeProperty(id)`, and `listMunicipalities()` for the "Comune" list of `PropertyFormView` (`GET /api/citizen/municipalities`, 3.1). `RoofValues` holds the roof values of the backend.

Fixed (issue #39): `CitizenGUI` also has `listCampaigns()` and `getCampaign(id)` (`CitizenCampaign`, `CampaignPackage`), `joinCampaign(campaignId:, packageId:, energySheetId:)` (`EnrollmentOutcome`) and `listEnergySheets()` (`EnergySheetSummary`). `CampaignStatuses` in the same file holds the labels of the campaign statuses (2.2) for the app. `HomeShell` passes its `citizenGui` and `userGui` to `CampaignsView`.

Fixed (issue #48, UC_GCI_15): `CitizenGUI` also has `startSheetGeneration(propertyId)` (`GET /api/citizen/properties/<id>/energy-sheet/summary` → `SheetGenerationSummary` with its `propertyData`, a `PropertyData`), `generateEnergySheet(propertyId)` (`POST /api/citizen/properties/<id>/energy-sheet` with an empty body → `EnergySheetSaved`: `energySheetId`, `message`) and `getEnergySheet(id)` (`GET /api/citizen/energy-sheets/<id>` → `EnergySheetDetails`: `id`, `generationDate`, `systemSize`, `batteryBenefit`, `incentives`, `recZone`, `propertyId`, `address`), with the paths `sheetSummaryPath(propertyId)` and `sheetGenerationPath(propertyId)`. `EnergySheetSummary` also keeps `propertyId` (nullable, so that summaries built without the API need none), for the sheets of a property in `PropertyDetailsView`.

Fixed (issue #49, RF_GCI_13, RF_GCI_11): `CitizenGUI` also has `getProfile()` (`GET /api/citizen/profile` → `CitizenProfile`: `firstName`, `lastName`, `email`, `iseeBand`, with `static CitizenProfile? fromJson(Map)`), `updateProfile(firstName:, lastName:)` (`PUT /api/citizen/profile`) and `updateCredentials(currentPassword:, newPassword:, newEmail:)` (`PUT /api/citizen/credentials`, with `newPassword` and `newEmail` null when they do not change), both returning the message of the backend, as `AdminGUI.updateRegion`; the paths are `profilePath` and `credentialsPath`. A malformed answer is `ApiException(internalErrorCode, systemErrorMessage)`. `ProfileView` sends `newPassword` null when its field is empty, and `newEmail` always (the field is filled in with the current e-mail).

Fixed (issue #14): `MunicipalityGUI` is a class of the web app, in `lib/municipality/municipality_gui.dart`, on the `ApiClient` of `UserGUI`: `getAvailablePackages()`, `createCampaign(data)`, `listCampaigns()`. `CampaignStatuses` in the same file holds the labels of 2.2. Each other component becomes a class when its first use case needs one.

Fixed (issue #35): `RegionGUI` is a class of the web app, in `lib/region/region_gui.dart`, on the `ApiClient` of `UserGUI`: `registerInstaller(data)` (`InstallerData` → `InstallerRegistered`) and `listInstallers()` (`InstallerSummary`). `OperatingAreas` in the same file holds the values and labels of the operating areas (2.2). `WebApp` takes an optional `regionGui`, as it does `municipalityGui`. Issue #37 adds `createMunicipality(data)` (`MunicipalityData` → `MunicipalityRegistered`) and `listMunicipalities()` (`MunicipalitySummary`, `GET /api/region/municipalities`), and `Provinces`, the codes and labels of the provinces (2.2).

Fixed (issue #44): `MunicipalityGUI` also has `listEnrollments(campaignId)`, `getEnrollmentStatistics(campaignId)` and `getEnrollmentMap(campaignId)`, returning `CampaignEnrollment`, `EnrollmentStatistics` and `EnrollmentMap` (`EnrollmentMapPoint`). `EnrollmentStatuses` holds the labels of the enrollment statuses and `IseeBands` (same name as the app's, in `citizen_gui.dart`) those of the ISEE bands (2.2) for the web app. `MunicipalityDashboardView` has `onOpenCampaign`, which `Routes` uses to open `EnrollmentMonitoringView` with the campaign as the route argument.

Fixed (issue #46): `MunicipalityGUI` also has `listCampaignLots(campaignId)` (`CampaignLotsData` with `LotCampaign`, `ManagedLot` and `LotEnrollment`; the packages of a lot are `PackageOption`), `createLot(campaignId, data)`, `updateLot(lotId, data)` (`LotData` → `LotSaved`) and `deleteLot(lotId)`. The labels of the lot statuses for the municipality ("Offerte aperte", "Offerte chiuse", 2.2) are `LotManagementView.statusLabel`, because `LotStatuses` of `installer_gui.dart` has the installer's labels. `MunicipalityDashboardView` has `onManageLots`, which `Routes` uses to open `LotManagementView`.

Fixed (issue #45): `InstallerGUI` is a class of the web app, in `lib/installer/installer_gui.dart`, on the `ApiClient` of `UserGUI`: `getOperatingArea()` (`InstallerProfile`), `listCampaigns(geoFilter)` (`InstallerCampaign`) and `listLots(campaignId)` (`CampaignLots`, `InstallerLot`, `LotPackage`). `LotStatuses` in the same file holds the labels of the lot statuses (2.2). `WebApp` takes an optional `installerGui`. Issue #47 adds `startOfferSubmission`, `submitOffer`, `updateOffer` and `withdrawOffer` (2.5) and `OfferStatuses`. `OfferInput.fromText` reads the price with the Italian comma and thousands dot ("1.400", "1350,50"); a text that is not a number is sent as it is, so that the backend lists it among the wrong fields.

Fixed (issue #36): `AdminGUI` is a class of the web app, in `lib/admin/admin_gui.dart`, on the `ApiClient` of `UserGUI`: `createRegion(data)` (`RegionData` → `RegionRegistered`) and `listRegions()` (`RegionSummary`). `WebApp` takes an optional `adminGui`. Issue #38 adds `updateRegion(regionId, data)` (`RegionData` → the message of the backend) and `regenerateRegionCredentials(regionId)` (→ `RegionRegistered`, sent with an empty JSON object as body).

### 5.4 Loading and errors (`RNF_US_1`)

Fixed: every action gets visual feedback (`RNF_US_1`). Forms highlight invalid fields and keep the valid ones (UC_GCO_1, UC_GR_4, UC_GI_2). Messages are the ones in section 4. The assistant shows the AI notice when it opens (`RNF_LE_4`). Maps show the OpenStreetMap attribution.

Fixed (issue #9): the shared widgets are in `src/shared/lib/widgets/` and exported by `brightside_core`. Their identifiers are in English; the text they show ("Riprova", "Caricamento in corso") is in Italian.

| Widget or function | Use |
|---|---|
| `LoadingIndicator()` | centred progress indicator while a request runs |
| `ErrorMessage({required String message, VoidCallback? onRetry})` | error that replaces the content of a screen; a "Riprova" button when `onRetry` is given |
| `showOutcome(BuildContext context, String message, {bool isError = false})` | outcome of an action in a SnackBar, with the error colours of the theme when `isError` is true |
| `fieldErrors(ApiException exception)` → `Map<String, String>` | for each field in `ApiException.fields`, the message to show as `errorText` of its `TextFormField` |

Issue #35: `InstallerRegistrationFormView` uses the keys of `fieldErrors` to give the invalid fields a red border, and shows the message once at the top of the form, under "ATTENZIONE!", like `CampaignCreationFormView` (UC_GR_4 mockup, pages 3 to 5). A database error is shown in the same place, and the values typed stay in the fields.

Exception (issue #14): `CampaignCreationFormView` does not use `fieldErrors`. As in the web UI spec (pages 4 to 6), the message is shown once, in red under "ATTENZIONE!", and the fields in `fields` only get a red border; a failed save is shown at the top of the page.

> TODO (skeleton owners): the state management library.

### 5.5 Style rules (Checkstyle)

CI runs the style check on every part (`ci.yml`): `ruff check` and `ruff format` on the backend, with the rules in `src/backend/ruff.toml`; `flutter analyze` and `dart format` on `src/app/`, `src/webapp/` and `src/shared/`.

Each Flutter project keeps the `analysis_options.yaml` created by `flutter create` (`flutter_lints`).

> TODO (team members): shared, stricter `analysis_options.yaml` for every Flutter project, and fix the code that breaks it.

---

## 6. Allowed libraries

Every new library is listed in the pull request with what it is for (`AGENTS.md`), and the reviewer checks it against this table. A library that is not in the table is added here in the same pull request. CI warns when `requirements*.txt` or `pubspec.yaml` change.

| Part | Allowed now | Source |
|---|---|---|
| Backend | Python 3.12, Flask, Flask-SQLAlchemy (ORM), Flask-Migrate (migrations), Flask-Cors, psycopg2-binary (PostgreSQL driver), python-dotenv (loads `.env` for `flask run`), pgvector (vector column, installs numpy), password hashing with `werkzeug.security` (installed with Flask), `itsdangerous` (signs the access tokens, 3.4; installed with Flask), `requests` (HTTP client of the `external/` connectors), gunicorn (WSGI server that starts the backend on Render), `tzdata` (time zones for `zoneinfo`, which Windows does not have: the date of today in Europe/Rome, 3.3) | `ci.yml`, SDD, issues #4, #5, #10, #12, #14 and #19 |
| Backend dev | ruff, pytest, pytest-cov, pytest-mock | `ci.yml` |
| Database | PostgreSQL (Neon), pgvector | SDD |
| Flutter | Flutter stable, `material_ui` (Material widgets: `package:flutter/material.dart` is deprecated since Flutter 3.47), `flutter_map` (map), `latlong2` (coordinates used by `flutter_map`), `http` (HTTP client), `shared_preferences` (session on the device) | SDD, issues #6, #7, #8, #9 and #11 |
| Flutter dev | `flutter_test`, `flutter_lints`, `mockito`, `build_runner` (mock generation) | `ci.yml`, issue #6 |
| CI only | `lcov_cobertura` (turns the Flutter coverage report into Cobertura XML, installed by the Flutter jobs) | `ci.yml` |

Versions are pinned in `src/backend/requirements.txt` and `requirements-dev.txt`.

Every Flutter project (`src/app`, `src/shared`, and `src/webapp` when it exists) declares in its `pubspec.yaml`, under `environment`, `sdk: ^3.14.0` and `flutter: ">=3.47.0"`. Flutter 3.47 is the first version with `material_ui` and the one that deprecates `package:flutter/material.dart`, so `flutter pub get` stops with a clear message on an older Flutter. The shared package uses `material_ui` too, for its widgets (issue #9). The team uses Flutter 3.50.1 (Dart 3.14) and CI the latest stable.

> TODO (team members): the state management library.

---

## 7. Test data

No personal data in the repository (`MAP.md`). Only test data are sent to the LLM (SDD 3.3.3.2). The names come from the RAD scenarios (3.4.1) and are fictional. The values are data the user sees, so they stay in Italian.

The data are in `src/backend/seed.py` and are loaded with `flask --app app seed`, after `flask --app app db upgrade`. The command empties every table first, so it can be run again at any time. Values marked "issue #5" were invented where the RAD gives none.

**Test accounts.** Every account has the password `BrightSide2026`, fictional and for development only. The username is the e-mail.

| Role | Username | Profile |
|---|---|---|
| Admin | `admin@example.com` | none |
| Region | `regione.campania@example.com` | Regione Campania, operator "Paolo" (SC_GR_4) |
| Municipality | `comune.cicciano@example.com` | Comune di Cicciano, NA, contact "Giuseppe" (SC_GCO_1) |
| Municipality | `comune.ottaviano@example.com` | Comune di Ottaviano, NA (SC_GI_1) |
| Municipality | `comune.nola@example.com` | Comune di Nola, NA (test plan TC_GI_1_3; issue #45) |
| Municipality | `comune.battipaglia@example.com` | Comune di Battipaglia, SA (test plan UC_GI_1; issue #45) |
| Installer | `solesud@example.com` | SoleSud S.r.l., contact "Vincenzo", VAT number `01234567890`, PEC `solesud@pec.example.com`, area "Campania" (SC_GR_4, SC_GI_1) |
| Installer | `vesuviana@example.com` | Fotovoltaica Vesuviana S.r.l., contact "Roberto", VAT number `07345120631` (the precondition of the test plan, TC_GR_4_5; issue #35), area "Napoli" (SC_GI_2) |
| Citizen | `giulia@example.com` | Giulia Esposito, Cicciano, ISEE band `LOWER_MIDDLE` (SC_GCI_15) |
| Citizen | `aderente01@example.com` … `aderente26@example.com` | the 26 members of the lots of "Ottaviano Solare 2027", no ISEE band, no property (issue #45) |
| Citizen | `aderente27@example.com` … `aderente35@example.com` | 9 fictional citizens of Cicciano enrolled in "Cicciano Solare" and in no lot, each with one home and one energy sheet, no ISEE band (RF_GCO_6, issue #46) |

**Other data.**

| Item | Data |
|---|---|
| Packages | "Solo impianto", "Impianto + batteria" (SC_GCO_1) |
| Campaign "Cicciano Solare" | Cicciano, open from 01/11/2026 to 31/01/2027, at least 50 enrollments, both packages (SC_GCO_1; dates issue #5) |
| Campaign "Ottaviano Solare 2027" | Ottaviano, open from 15/11/2026 to 31/03/2027, at least 30 enrollments, both packages (SC_GI_1; dates and threshold issue #5) |
| Lots of "Ottaviano Solare 2027" | "Lotto 1": 8 homes, 36 kWp, "Solo impianto" (issue #5). "Lotto 2": 12 homes, 54 kWp, both packages (SC_GI_2). "Lotto 3": 6 homes, 27 kWp, both packages, closed (test plan UC_GI_1; issue #45). Offers close on 20/03/2027 for all three |
| Enrollments in the lots | One active enrollment per home: "Lotto 1" 8 "Solo impianto"; "Lotto 2" 5 "Solo impianto" and 7 "Impianto + batteria" (UC_GI_1 mockup); "Lotto 3" 4 and 2 (issue #45) |
| Campaign "Nola Energia 2027" | Nola, scheduled: open from 01/03/2027 to 31/03/2027, at least 40 enrollments, both packages, no lots (TC_GI_1_3; dates issue #45) |
| Campaign "Battipaglia Sole" | Battipaglia, open from 10/11/2026 to 15/02/2027, at least 25 enrollments, "Solo impianto", no lots: outside the area of Fotovoltaica Vesuviana (test plan UC_GI_1; dates issue #45) |
| Offer | SoleSud on "Lotto 1": 1,450 €/kWp, 10 years of warranty, 45 days (issue #5). "Lotto 2" has no offer, for SC_GI_2 |
| Property | Giulia's home, Via Roma 10, Cicciano: pitched roof facing south, 30 m², 3 kW, 3,200 kWh per year (SC_GCI_15; other values issue #5) |
| Energy sheet | from Giulia's home, 20/11/2026, 2.5 kWp, REC zone "CER Cicciano" (issue #5) |
| Enrollment | Giulia in "Cicciano Solare" with "Impianto + batteria" and her energy sheet (SC_GCI_15) |
| Enrollments in no lot | 9 more active enrollments in "Cicciano Solare", of `aderente27` … `aderente35`, in no lot, to form lots from: 5 "Solo impianto" and 4 "Impianto + batteria", dated 12–16/11/2026 (before Giulia's). Each has a home in Cicciano with coordinates around 40.96, 14.54 (pitched roof facing south) and an energy sheet of 2.5 to 6 kWp, 35.3 kWp in all (RF_GCO_6, issue #46) |
| Assistant | 2 office contacts, 2 static FAQs, 1 knowledge base content without embedding (issue #17 adds the embeddings). No conversations |

> TODO (team members): confirm the values marked "issue #5".
