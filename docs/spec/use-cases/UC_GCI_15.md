# UC_GCI_15 · Energy Sheet Generation

Source: RAD 3.4.2.2 (`C10_RAD.docx`, version 0.50 of 20/11/2026; use case version 0.2 of 10/11/2026, author Marco Visone), translated with the names of `docs/conventions.md` section 2.
Italian text the user sees (button labels, messages) is kept in Italian.

| Item | Value |
|---|---|
| ID | UC_GCI_15 |
| Name | Energy Sheet Generation («Generazione Scheda Energetica») |
| Requirement | RF_GCI_15 |
| Description | A citizen fills in and saves the energy sheet of one of their properties. |
| Primary actor | Citizen |
| Secondary actors | none |
| Entry condition | The citizen has logged in AND is in the «I miei immobili» section (`MyPropertiesView`) AND has registered at least one property with its annual consumption and its technical data. |
| Exit condition on success | The energy sheet of the property is validated and saved, linked to the property and to the citizen's profile, and the system shows a confirmation message. |
| Exit condition on failure | The data are not saved and the system shows an error message to the citizen. |
| Priority | High |
| Estimated frequency | 5,000 a month |
| Extension point | none |
| Generalization of | none |

## Main flow

| Step | Actor | Action |
|---|---|---|
| 1 | Citizen | Selects from the list the property for which they want to generate the energy sheet. |
| 2 | System | Shows the summary of the data recorded for the property (address, roof type and orientation, available area, contracted power and annual consumption). |
| 3 | Citizen | Checks the data and confirms the generation with the «Genera scheda» button. |
| 4 | System | Checks that the data of the property are complete, generates the energy sheet, saves it in the database linked to the property and to the citizen's profile, and shows the message «Scheda energetica salvata con successo». |

## I. Alternative flow: the citizen cancels the generation

| Step | Actor | Action |
|---|---|---|
| 3.a1 | Citizen | Selects the «Annulla» button. |
| 3.a2 | System | Cancels the operation and takes the citizen back to the main screen of their user area. |

## II. Alternative flow: incomplete property data

| Step | Actor | Action |
|---|---|---|
| 2.a1 | System | Finds that some data needed for the selected property are missing (for example the annual consumption), shows a message that says which ones, and offers to complete them through the management of the property or of the consumption. |

## I. Error flow: data persistence error

| Step | Actor | Action |
|---|---|---|
| 4.b1 | System | Because of a failure it cannot save; it shows an error message and asks the citizen to try again later. |

## Notes

none

## Special requirements

none

## Notes of the translation (issue #48)

- The RAD repeats the text of step 2.a1 twice; it is written once here.
- The sequence diagram SD_GCI_15 (`docs/spec/models/seq_UC_GCI_15.puml`) numbers the cancel flow 1.a1–1.a3; the use case numbers it 3.a1–3.a2. Both describe the same flow.
- Incomplete data (2.a1): as in the test plan (`docs/spec/test/cp_UC_GCI_15.md`), the backend reports the missing data with `InvalidDataError` (400) and their names in `fields`; the app lists their labels («Indirizzo», «Tipologia del tetto», «Orientamento del tetto», «Superficie disponibile», «Potenza impegnata», «Consumi annui») with the message «Dati dell'immobile incompleti: completali prima di generare la scheda» and offers «Completa dati immobile» or «Inserisci consumi annui» (issue #48).
- Cancel (3.a1–3.a2): the «main screen of the user area» is «I miei immobili» (`MyPropertiesView`), where the use case starts. `cancel_generation()` has no effect on the server and no route (issue #48).
- Step 4, the error message of 4.b1 is the one of SD_GCI_15: «Errore di sistema, riprovare più tardi».
- Step 4, the size of the system (`EnergySheet.system_size`) comes from `PlantCalculationService.calculate_plant` (RF_GCI_7, issue #51), which asks PVGIS. When PVGIS does not answer, nothing is saved and the citizen gets «Il servizio di calcolo non risponde, riprovare più tardi» (`ExternalServiceError`, 503). `battery_benefit`, `incentives` and `rec_zone` stay empty and are shown as «Non disponibile». Each generation adds a new sheet; the details of the property list its sheets (issue #48).
- The entry condition is checked by the system in step 2 (flow 2.a1): a property without its technical data or its annual consumption can be selected, and gets the warning.
