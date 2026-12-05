# cp_UC_GCI_15 · Energy Sheet Generation: category partition and test frames

Source: test plan `C10_TP.docx` (version 0.4 of 02/12/2026), section 9.3, Trello TR64, author MV. Requirement RF_GCI_15 (data from RF_GCI_1 and RF_GCI_2).
Translated with the names of `docs/conventions.md` section 2. Test case IDs as in the test plan.

## Method under test

`EnergySheetGenerationService.start_sheet_generation(property_id)` for steps 1–2 (read with `get_property_data(property_id)` and completeness check), `EnergySheetGenerationService.generate_energy_sheet(property_data)` for steps 3–4 (which delegates to `check_data_completeness(property_data)` and to `CitizenDAO`: `get_authenticated_citizen()` and `save_energy_sheet(property_data, property, citizen)`) and `EnergySheetGenerationService.cancel_generation()` for the cancel (SD_GCI_15).

## Categories, choices and constraints

| Parameter | Category | Choices |
|---|---|---|
| `address` (Indirizzo) | Presence [IN] | 1. missing (empty string or only spaces) [error] · 2. present [property IN_OK] |
| `roof_type` (Tipologia del Tetto) | Presence [TT] | 1. missing (None or empty) [error] · 2. present [property TT_OK] |
| `roof_orientation` (Orientamento del Tetto) | Presence [OR] | 1. missing (None or empty) [error] · 2. present [property OR_OK] |
| `available_area` (Superficie Disponibile) | Presence [SU] | 1. missing (None) [error] · 2. present [property SU_OK] |
| `contracted_power` (Potenza Impegnata) | Presence [PI] | 1. missing (None) [error] · 2. present [property PI_OK] |
| `annual_consumption` (Consumi Annui) | Presence [CO] | 1. missing (None: consumption not recorded) [error] · 2. present [property CO_OK] |
| User condition: command on the summary | Choice of the citizen [CM] | 1. «Annulla» (`cancel_generation()`) [single] · 2. «Genera scheda» (`generate_energy_sheet(property_data)`) [property CM_OK] |
| System condition: database | Save [DB] | 1. persistence error during the save (`DataPersistenceError`) [if CM_OK] [single] [error] · 2. save succeeded [if CM_OK] [property DB_OK] |

## Notes

- Preconditions: the citizen Giulia is logged in and is in the «I miei immobili» section (`MyPropertiesView`); the property «Via Roma 12, 80033 Cicciano (NA)» is registered; the database holds N energy sheets before the test. Simulated system date: 26 November 2026.
- Missing-data frames: for each frame the property is registered with only the given datum missing; the other data stay those of the right frame. In `Property` the address (`address: str`) is not optional, so the missing datum is the empty string; the other five fields are optional and the missing datum is None. The formal validity of each value (for example negative numbers) is checked when the data are entered (RF_GCI_1, RF_GCI_2), not in this use case.
- Incomplete data: in SD_GCI_15 the check already happens in `start_sheet_generation(property_id)` (`showIncompleteDataWarning()`) and is repeated in `check_data_completeness(property_data)`; the expected outcome names the missing fields, reported with `InvalidDataError` (400) and the list of the fields.
- Cancel: in SD_GCI_15 it goes through the control object (`cancel_generation()` → `redirectToUserArea()`), so it has a frame.
- Links: the right frame checks that the saved `EnergySheet` has the `property_id` of the property, the `citizen_id` of Giulia and a `generation_date` equal to the system date.

## Notes of the translation (issue #48)

- The data of the frames are not those of the seed (`docs/conventions.md` 7), where Giulia's property is «Via Roma 10, 80033 Cicciano (NA)» with 30 m² and the roof values of the backend («A falda», «Sud»). The service tests build the property of each frame on the seed database (SQLite) with the values written below; the frames that need PVGIS use a mocked `PlantCalculationService`, so «Falda inclinata» is never sent to PVGIS. The other tests mock only `PvgisClient`.
- The simulated date is passed to `EnergySheetGenerationService` as a clock that returns 26/11/2026 (`docs/conventions.md` 3.3).
- Field names in `fields` are the JSON keys: `address`, `roofType`, `roofOrientation`, `availableArea`, `contractedPower`, `annualConsumption`. The service raises them in snake_case, as in the frames below. `GET /api/citizen/properties/<id>/energy-sheet/summary` and `POST /api/citizen/properties/<id>/energy-sheet` both answer 400 for incomplete data.
- TC_GCI_15_7: `cancel_generation()` has no effect on the server and no route; the pytest test calls it and counts the sheets, and the widget test checks that «Annulla» goes back to «I miei immobili» without calling the server.
- TC_GCI_15_8: the failed save is simulated with a DAO whose `save_energy_sheet` raises `DataPersistenceError` (service and API), and with an energy sheet the database refuses (DAO test, SQLite); in both cases no row is added.
- TC_GCI_15_1 to TC_GCI_15_9 are pytest tests of the service on the seed data (`src/backend/tests/services/citizen/test_energy_sheet_generation_service.py`). The parts of the outcome the user sees (labels of the missing data, buttons to the property form or the consumption screen, success and error messages, «Riprova») are widget tests of the app with the same IDs (`src/app/test/citizen/energy_sheet_generation_test.dart`), with a mocked `CitizenGUI`.
- The messages are in `docs/conventions.md` 4.2.

## Test frames

| Test case | Frame | Concrete input | Expected outcome |
|---|---|---|---|
| TC_GCI_15_1 | IN1 | address: "" · roof_type: "Falda inclinata" · roof_orientation: "Sud" · available_area: 40 m² · contracted_power: 3 kW · annual_consumption: 3,200 kWh | Wrong (alternative flow II): message that names the missing datum (Indirizzo) and offers to complete it from the property management; summary not shown. `InvalidDataError` (400), field `address`. No sheet generated (EnergySheet rows: N). |
| TC_GCI_15_2 | IN2, TT1 | address: "Via Roma 12, 80033 Cicciano (NA)" · roof_type: None · roof_orientation: "Sud" · available_area: 40 m² · contracted_power: 3 kW · annual_consumption: 3,200 kWh | Wrong (alternative flow II): message that names the missing datum (Tipologia del tetto) and offers to complete it from the property management. `InvalidDataError` (400), field `roof_type`. No sheet generated (EnergySheet rows: N). |
| TC_GCI_15_3 | IN2, TT2, OR1 | address: "Via Roma 12, 80033 Cicciano (NA)" · roof_type: "Falda inclinata" · roof_orientation: None · available_area: 40 m² · contracted_power: 3 kW · annual_consumption: 3,200 kWh | Wrong (alternative flow II): message that names the missing datum (Orientamento del tetto) and offers to complete it from the property management. `InvalidDataError` (400), field `roof_orientation`. No sheet generated (EnergySheet rows: N). |
| TC_GCI_15_4 | IN2, TT2, OR2, SU1 | address: "Via Roma 12, 80033 Cicciano (NA)" · roof_type: "Falda inclinata" · roof_orientation: "Sud" · available_area: None · contracted_power: 3 kW · annual_consumption: 3,200 kWh | Wrong (alternative flow II): message that names the missing datum (Superficie disponibile) and offers to complete it from the property management. `InvalidDataError` (400), field `available_area`. No sheet generated (EnergySheet rows: N). |
| TC_GCI_15_5 | IN2, TT2, OR2, SU2, PI1 | address: "Via Roma 12, 80033 Cicciano (NA)" · roof_type: "Falda inclinata" · roof_orientation: "Sud" · available_area: 40 m² · contracted_power: None · annual_consumption: 3,200 kWh | Wrong (alternative flow II): message that names the missing datum (Potenza impegnata) and offers to complete it from the property management. `InvalidDataError` (400), field `contracted_power`. No sheet generated (EnergySheet rows: N). |
| TC_GCI_15_6 | IN2, TT2, OR2, SU2, PI2, CO1 | address: "Via Roma 12, 80033 Cicciano (NA)" · roof_type: "Falda inclinata" · roof_orientation: "Sud" · available_area: 40 m² · contracted_power: 3 kW · annual_consumption: None | Wrong (alternative flow II): message that names the missing datum (Consumi annui) and offers to complete it from the consumption management. `InvalidDataError` (400), field `annual_consumption`. No sheet generated (EnergySheet rows: N). |
| TC_GCI_15_7 | IN2, TT2, OR2, SU2, PI2, CO2, CM1 | address: "Via Roma 12, 80033 Cicciano (NA)" · roof_type: "Falda inclinata" · roof_orientation: "Sud" · available_area: 40 m² · contracted_power: 3 kW · annual_consumption: 3,200 kWh · command: «Annulla» | Right (alternative flow I): operation cancelled (`cancel_generation()`) and back to the main screen of the user area; no sheet saved (EnergySheet rows: N). |
| TC_GCI_15_8 | IN2, TT2, OR2, SU2, PI2, CO2, CM2, DB1 | address: "Via Roma 12, 80033 Cicciano (NA)" · roof_type: "Falda inclinata" · roof_orientation: "Sud" · available_area: 40 m² · contracted_power: 3 kW · annual_consumption: 3,200 kWh · command: «Genera scheda» (`save_energy_sheet` fails) | Wrong (error flow I): message «Errore di sistema, riprovare più tardi»; nothing saved. `DataPersistenceError` (500) (EnergySheet rows: N). |
| TC_GCI_15_9 | IN2, TT2, OR2, SU2, PI2, CO2, CM2, DB2 | address: "Via Roma 12, 80033 Cicciano (NA)" · roof_type: "Falda inclinata" · roof_orientation: "Sud" · available_area: 40 m² · contracted_power: 3 kW · annual_consumption: 3,200 kWh · command: «Genera scheda» | Right (main flow): message «Scheda energetica salvata con successo»; sheet linked to the property «Via Roma 12» and to Giulia's profile, with generation date 26 November 2026 (EnergySheet rows: N + 1). |
