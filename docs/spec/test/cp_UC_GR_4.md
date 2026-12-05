# cp_UC_GR_4 · Generate Installer Credentials: category partition and test frames

Source: test plan `C10_TP.docx` (version 0.4 of 02/12/2026), section 9.5, Trello TR62, author AS. Requirement RF_GR_4.
Translated with the names of `docs/conventions.md` section 2. Test case IDs as in the test plan.

## Method under test

`InstallerRegistrationService.register_installer(installer_data)`, which delegates to `InstallerDataValidator.validate_installer_data(installer_data)` (completeness, format and uniqueness of the VAT number) and to `CredentialsManager.generate_credentials(Role.INSTALLER)`; persistence through `RegionDAO` (`Installer`) and `UserDAO` (`Credentials`).

## Categories, choices and constraints

| Parameter | Category | Choices |
|---|---|---|
| `company_name` (Nome Azienda) | Length [NA] | 1. length 0 (empty or only spaces) [error] · 2. length > 255 characters (the `Installer.company_name` column) [error] · 3. 0 < length ≤ 255 [property NA_OK] |
| `vat_number` (Partita IVA) | Format [FP] | 1. empty [error] · 2. not 11 digits (wrong length or characters that are not digits) [error] · 3. exactly 11 digits [property FP_OK] |
| | Uniqueness [UP] | 1. VAT number already registered in the database [if FP_OK] [error] · 2. VAT number not in the database [if FP_OK] [property UP_OK] |
| `certified_email` (PEC Aziendale) | Format [FE] | 1. empty [error] · 2. invalid format (no «@» or no domain) [error] · 3. format text@domain.extension [property FE_OK] |
| `contact_person` (Referente) | Presence [RE] | 1. empty [error] · 2. filled in [property RE_OK] |
| `operating_area` (Area Operativa) | Selection [AO] | 1. no area selected [error] · 2. an area selected among the provinces of Campania [property AO_OK] |
| System condition: database | Connection [DB] | 1. database connection error (`DatabaseConnectionError`) [single] [error] · 2. connection up and save succeeded [property DB_OK] |

## Notes

- Preconditions: the region user (Paolo) is logged in and is on `InstallerRegistrationFormView`, in the «Gestione Installatori» section; the database holds N installers, among them «Fotovoltaica Vesuviana S.r.l.» with VAT number 07345120631, and M credentials.
- Method: the use case has no sequence diagram: the method names are those proposed for the RAD control objects (3.4.3.3) and must be confirmed in the ODD.
- Errors: missing or invalid data and a VAT number already registered are reported with `InvalidDataError` (400) and the list of the fields; an unreachable database with `DatabaseConnectionError` (503), as planned for `InstallerRegistrationService`.
- Credentials: the right frame checks that the password is saved only as a salted hash (`password_hash` different from the password shown), as in SR_1 and `RNF_AF_1`, and that the credentials have `role = INSTALLER` and `active = True`.
- Outside the method: sending the credentials by PEC (step 6) happens outside the system; cancelling after a duplicate VAT number (4.a3) is handled by the boundary.

## Notes of the translation (issue #35)

- Names in the code (`docs/conventions.md` 1.1, 2.3): the method is `InstallerRegistrationService.register_installer(installer_data, region_id)`, where `region_id` is the `user_id` of the token of the region. The credentials come from `UserController.new_credentials(certified_email, Role.INSTALLER)`, which calls `CredentialsManager.generate_password()` and `hash_password()`, and are saved together with the installer by `RegionDAO.save_installer(installer)` in one transaction (issue #13): the test plan's `CredentialsManager.generate_credentials(Role.INSTALLER)` does not exist as a method.
- Area operativa: the test plan writes «Provincia di Salerno»; the database and the REST API keep only the name of the territory («Salerno»; «Campania» for the whole region, issue #35, `docs/conventions.md` 2.2). The form shows «Provincia di Salerno» as the label.
- The precondition's VAT number 07345120631 of «Fotovoltaica Vesuviana S.r.l.» is in the seed data since issue #35 (`docs/conventions.md` 7).
- A VAT number already registered is an `InvalidDataError` (400) on `vat_number`, as in the test plan (issue #35 proposed `ConflictError` 409; the test plan was chosen).
- Field names in `fields` are the JSON keys: `companyName`, `vatNumber`, `certifiedEmail`, `contactPerson`, `operatingArea`. The service raises them in snake_case, as in the frames below.
- The messages of each case are in `docs/conventions.md` 4.2.
- TC_GR_4_1 to TC_GR_4_11 are pytest tests of the service on the seed data (SQLite, `src/backend/tests/services/region/`); N and M are counted in the database before and after. The parts of the outcome the user sees (highlighted field, data kept, credentials ready to copy, database message) are widget tests of the web app with the same IDs (`src/webapp/test/region/`), with a mocked `RegionGUI`.
- Not a frame of the test plan: a PEC already used as the username of another account gets `ConflictError` (409) on `certified_email`, «PEC aziendale già registrata nel sistema» (tests `test_rf_gr_4_pec_already_used_is_a_conflict` and `'RF_GR_4 PEC already used is highlighted'`).

## Test frames

| Test case | Frame | Concrete input | Expected outcome |
|---|---|---|---|
| TC_GR_4_1 | NA1 | company_name: "" · vat_number: "05218790652" · certified_email: "solesud@pec.it" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" | Wrong (flow II): Nome Azienda highlighted, explanatory message, correct data kept. `InvalidDataError` (400), field `company_name`. No credentials generated (Installer: N; Credentials: M). |
| TC_GR_4_2 | NA2 | company_name: a string of 256 characters · vat_number: "05218790652" · certified_email: "solesud@pec.it" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" | Wrong (flow II): Nome Azienda highlighted, message on the length, correct data kept. `InvalidDataError` (400), field `company_name` (Installer: N; Credentials: M). |
| TC_GR_4_3 | NA3, FP1 | company_name: "SoleSud S.r.l." · vat_number: "" · certified_email: "solesud@pec.it" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" | Wrong (flow II): Partita IVA highlighted, explanatory message, correct data kept. `InvalidDataError` (400), field `vat_number` (Installer: N; Credentials: M). |
| TC_GR_4_4 | NA3, FP2 | company_name: "SoleSud S.r.l." · vat_number: "0521879065A" · certified_email: "solesud@pec.it" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" | Wrong (flow II): Partita IVA highlighted, message on the format (11 digits), correct data kept. `InvalidDataError` (400), field `vat_number` (Installer: N; Credentials: M). |
| TC_GR_4_5 | NA3, FP3, UP1 | company_name: "Vesuviana Impianti S.r.l." · vat_number: "07345120631" · certified_email: "solesud@pec.it" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" | Wrong (flow I): registration stopped, Partita IVA highlighted, message «Attenzione: Partita IVA già registrata nel sistema». `InvalidDataError` (400), field `vat_number` (Installer: N; Credentials: M). |
| TC_GR_4_6 | NA3, FP3, UP2, FE1 | company_name: "SoleSud S.r.l." · vat_number: "05218790652" · certified_email: "" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" | Wrong (flow II): PEC Aziendale highlighted, explanatory message, correct data kept. `InvalidDataError` (400), field `certified_email` (Installer: N; Credentials: M). |
| TC_GR_4_7 | NA3, FP3, UP2, FE2 | company_name: "SoleSud S.r.l." · vat_number: "05218790652" · certified_email: "solesud.pec.it" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" | Wrong (flow II): PEC Aziendale highlighted, message on the format (no «@»), correct data kept. `InvalidDataError` (400), field `certified_email` (Installer: N; Credentials: M). |
| TC_GR_4_8 | NA3, FP3, UP2, FE3, RE1 | company_name: "SoleSud S.r.l." · vat_number: "05218790652" · certified_email: "solesud@pec.it" · contact_person: "" · operating_area: "Provincia di Salerno" | Wrong (flow II): Referente highlighted, explanatory message, correct data kept. `InvalidDataError` (400), field `contact_person` (Installer: N; Credentials: M). |
| TC_GR_4_9 | NA3, FP3, UP2, FE3, RE2, AO1 | company_name: "SoleSud S.r.l." · vat_number: "05218790652" · certified_email: "solesud@pec.it" · contact_person: "Vincenzo Esposito" · operating_area: None | Wrong (flow II): Area Operativa highlighted, explanatory message, correct data kept. `InvalidDataError` (400), field `operating_area` (Installer: N; Credentials: M). |
| TC_GR_4_10 | NA3, FP3, UP2, FE3, RE2, AO2, DB1 | company_name: "SoleSud S.r.l." · vat_number: "05218790652" · certified_email: "solesud@pec.it" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" (database unreachable) | Wrong (error flow I): message «Impossibile connettersi al database, riprovare più tardi», asking to try again later. `DatabaseConnectionError` (503) (Installer: N; Credentials: M). |
| TC_GR_4_11 | NA3, FP3, UP2, FE3, RE2, AO2, DB2 | company_name: "SoleSud S.r.l." · vat_number: "05218790652" · certified_email: "solesud@pec.it" · contact_person: "Vincenzo Esposito" · operating_area: "Provincia di Salerno" | Right (main flow): message «Azienda registrata con successo» with the generated credentials ready to copy (`RegistrationOutcomeView`); password saved only as a salted hash; credentials with `role = INSTALLER` (Installer: N + 1; Credentials: M + 1). |
