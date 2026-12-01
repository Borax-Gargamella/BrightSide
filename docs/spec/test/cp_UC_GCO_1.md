# cp_UC_GCO_1 · Campaign Creation: category partition and test frames

Source: test plan `C10_TP.pdf` (TP_BrightSide V0.3), section 9.4, Trello TR61, author NMR. Requirement RF_GCO_1.
Translated with the names of `docs/conventions.md` section 2. Test case IDs as in the test plan.

## Method under test

`CampaignCreationService.create_campaign(campaign_data)` (SD_GCO_1, step 3.1), which delegates to `CampaignValidator.validate_campaign_data(campaign_data)`, to `determine_initial_status(opening_date)` and to `MunicipalityDAO.save_campaign(campaign_data, status, municipality)`.

## Categories, choices and constraints

| Parameter | Category | Choices |
|---|---|---|
| `name` (Nome Campagna) | Length [LN] | 1. length 0 (empty or only spaces) [error] · 2. length > 255 characters (the `Campaign.name` column) [error] · 3. 0 < length ≤ 255 [property LN_OK] |
| `opening_date` (Data di Apertura) | Presence [PA] | 1. missing (None) [error] · 2. a valid date [property PA_OK] |
| | Time validity [VA] | 1. `opening_date` < today [if PA_OK] [error] · 2. `opening_date` = today [if PA_OK] [property OPEN_TODAY] · 3. `opening_date` > today [if PA_OK] [property OPEN_FUTURE] |
| `closing_date` (Data di Chiusura) | Presence [PC] | 1. missing (None) [error] · 2. a valid date [property PC_OK] |
| | Time consistency [VC] | 1. `closing_date` < `opening_date` [if PA_OK and PC_OK] [error] · 2. `closing_date` ≥ `opening_date` [if PA_OK and PC_OK] [property VC_OK] |
| `min_enrollments` (Soglia Minima di Adesioni) | Numeric validity [VS] | 1. empty or not a number [error] · 2. integer ≤ 0 [error] · 3. integer > 0 [property VS_OK] |
| `packages` (Pacchetti Ammessi) | Selection and validity [VP] | 1. no package (empty list) [error] · 2. a package not among those returned by `get_available_packages()` («Solo impianto», «Impianto + batteria») [error] · 3. at least one available package [property VP_OK] |
| User command on the form | Municipality's choice [CM] | 1. «Annulla» before the final confirmation [single] · 2. confirm [property CM_OK] |
| System condition: database | Save [DB] | 1. system or connection error while saving (`DataPersistenceError`) [if CM_OK] [single] [error] · 2. connection up and save succeeded [if CM_OK] [property DB_OK] |

## Notes

- Preconditions: the user of the Comune di Cicciano is logged in and is on `CampaignCreationFormView`; the database holds N campaigns before the test. Simulated system date: **26 November 2026**.
- Initial status: computed by `determine_initial_status(opening_date)`, not entered by the user: «Aperta» (`CampaignStatus.OPEN`) if the opening date is today, «Programmata» (`CampaignStatus.SCHEDULED`) if it is in the future.
- Errors, as in SD_GCO_1: inconsistent dates → `InconsistentDatesError` (400, alternative flow II); missing or invalid fields → `InvalidDataError` (400, alternative flow III) with the list of fields; failed save → `DataPersistenceError` (500, error flow I).
- Cancel: handled by the boundary (`selectCancel()` → `closeFormAndReturnToDashboard()`); TC_GCO_1_14 checks that `create_campaign` is not called and that nothing is written.
- Name length: the 255-character limit is not in the use case; it is the limit of the `Campaign.name` column. TC_GCO_1_13 checks that the value is refused as invalid data before saving.

## Notes of the translation (issue #14)

- The concrete inputs below are those of the test plan, with dates in `DD/MM/YYYY` as in the form. The REST API (`docs/conventions.md` 3.1) receives ISO dates (`2026-12-01`) and, instead of package names, `packageIds`: the ids of the packages with those names in the seed data. «Solo batteria» (TC_GCO_1_9) is an id that does not exist.
- The frames depend on the fixed date of 26/11/2026: the tests give `CampaignCreationService` a clock that returns it.
- Field names in `fields` are the JSON keys: `name`, `openingDate`, `closingDate`, `minEnrollments`, `packageIds` (the field `packages` of the frames below).
- TC_GCO_1_1 to TC_GCO_1_13 are pytest tests (`src/backend/tests/services/municipality/`); TC_GCO_1_14 is a widget test of the web app (`src/webapp/test/municipality/`). TC_GCO_1_11 cannot check the visibility to the citizens yet (no citizen campaign endpoint): it checks the status, the municipality and the packages.

## Test frames

| Test case | Frame | Concrete input | Expected outcome |
|---|---|---|---|
| TC_GCO_1_1 | LN1 | name: "" · opening_date: 01/12/2026 · closing_date: 20/12/2026 · min_enrollments: 50 · packages: ["Solo impianto"] | Wrong (flow III): Nome Campagna highlighted, explanatory error message. `InvalidDataError` (400), field `name`. No campaign created (N rows). |
| TC_GCO_1_2 | LN3, PA1 | name: "Cicciano Solare" · opening_date: None · closing_date: 20/12/2026 · min_enrollments: 50 · packages: ["Solo impianto"] | Wrong (flow III): Data di Apertura highlighted, explanatory error message. `InvalidDataError` (400), field `opening_date`. N rows. |
| TC_GCO_1_3 | LN3, PA2, VA1 | name: "Cicciano Solare" · opening_date: 20/11/2026 · closing_date: 20/12/2026 · min_enrollments: 50 · packages: ["Solo impianto"] | Wrong (flow II): date fields highlighted, warning for an opening date before today. `InconsistentDatesError` (400). N rows. |
| TC_GCO_1_4 | LN3, PA2, VA3, PC1 | name: "Cicciano Solare" · opening_date: 01/12/2026 · closing_date: None · min_enrollments: 50 · packages: ["Solo impianto"] | Wrong (flow III): Data di Chiusura highlighted, explanatory error message. `InvalidDataError` (400), field `closing_date`. N rows. |
| TC_GCO_1_5 | LN3, PA2, VA3, PC2, VC1 | name: "Cicciano Solare" · opening_date: 15/12/2026 · closing_date: 10/12/2026 · min_enrollments: 50 · packages: ["Solo impianto"] | Wrong (flow II): date fields highlighted, warning for a closing date before the opening date. `InconsistentDatesError` (400). N rows. |
| TC_GCO_1_6 | LN3, PA2, VA3, PC2, VC2, VS1 | name: "Cicciano Solare" · opening_date: 01/12/2026 · closing_date: 20/12/2026 · min_enrollments: "" · packages: ["Solo impianto"] | Wrong (flow III): Soglia Minima highlighted, message for a missing or non-numeric value. `InvalidDataError` (400), field `min_enrollments`. N rows. |
| TC_GCO_1_7 | LN3, PA2, VA3, PC2, VC2, VS2 | name: "Cicciano Solare" · opening_date: 01/12/2026 · closing_date: 20/12/2026 · min_enrollments: 0 · packages: ["Solo impianto"] | Wrong (flow III): Soglia Minima highlighted, message for a threshold ≤ 0. `InvalidDataError` (400), field `min_enrollments`. N rows. |
| TC_GCO_1_8 | LN3, PA2, VA3, PC2, VC2, VS3, VP1 | name: "Cicciano Solare" · opening_date: 01/12/2026 · closing_date: 20/12/2026 · min_enrollments: 50 · packages: [] | Wrong (flow III): Pacchetti Ammessi highlighted, message for no selection. `InvalidDataError` (400), field `packages`. N rows. |
| TC_GCO_1_9 | LN3, PA2, VA3, PC2, VC2, VS3, VP2 | name: "Cicciano Solare" · opening_date: 01/12/2026 · closing_date: 20/12/2026 · min_enrollments: 50 · packages: ["Solo batteria"] | Wrong (flow III): Pacchetti Ammessi highlighted, message for an invalid package. `InvalidDataError` (400), field `packages`. N rows. |
| TC_GCO_1_10 | LN3, PA2, VA3, PC2, VC2, VS3, VP3, CM2, DB1 | name: "Cicciano Solare" · opening_date: 01/12/2026 · closing_date: 20/12/2026 · min_enrollments: 50 · packages: ["Solo impianto", "Impianto + batteria"] (`save_campaign` fails) | Wrong (error flow I): message «Impossibile salvare la campagna a causa di un errore di sistema. Riprovare più tardi»; transaction rolled back, previous state restored. `DataPersistenceError` (500). N rows. |
| TC_GCO_1_11 | LN3, PA2, VA2, PC2, VC2, VS3, VP3, CM2, DB2 | name: "Cicciano Solare" · opening_date: 26/11/2026 · closing_date: 20/12/2026 · min_enrollments: 50 · packages: ["Solo impianto", "Impianto + batteria"] | Right (main flow): «Campagna creata con successo»; campaign saved with status «Aperta» (`CampaignStatus.OPEN`), linked to the municipality and to both packages, visible to the citizens of the municipality. N + 1 rows. |
| TC_GCO_1_12 | LN3, PA2, VA3, PC2, VC2, VS3, VP3, CM2, DB2 | name: "Cicciano Solare 2027" · opening_date: 10/01/2027 · closing_date: 28/02/2027 · min_enrollments: 40 · packages: ["Solo impianto"] | Right (main flow): «Campagna creata con successo»; campaign saved with status «Programmata» (`CampaignStatus.SCHEDULED`). N + 1 rows. |
| TC_GCO_1_13 | LN2 | name: a string of 256 characters · opening_date: 01/12/2026 · closing_date: 20/12/2026 · min_enrollments: 50 · packages: ["Solo impianto"] | Wrong (flow III): Nome Campagna highlighted, message on the maximum length. `InvalidDataError` (400), field `name`. N rows. |
| TC_GCO_1_14 | LN3, PA2, VA3, PC2, VC2, VS3, VP3, CM1 | name: "Cicciano Solare" · opening_date: 01/12/2026 · closing_date: 20/12/2026 · min_enrollments: 50 · packages: ["Solo impianto"] · command: «Annulla» | Right (alternative flow I): form closed without saving, back to the municipality dashboard (`MunicipalityDashboardView`); `create_campaign` not called. N rows. |
