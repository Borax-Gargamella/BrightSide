# UC_GCO_1 · Campaign Creation

Source: RAD 3.4.2.3 (`C10_RAD.docx`, version 0.2 of 10/11/2026, author Nello Manuel Russo), translated with the names of `docs/conventions.md` section 2.
Italian text the user sees (button labels, messages) is kept in Italian.

| Item | Value |
|---|---|
| ID | UC_GCO_1 |
| Name | Campaign Creation («Creazione Campagna») |
| Requirement | RF_GCO_1 |
| Description | A user who represents the municipality defines, configures and publishes a new group-purchase campaign, setting its operating and time parameters and the packages admitted for the citizens. |
| Primary actor | Municipality |
| Secondary actors | none |
| Entry condition | The municipality user has logged in AND is on the municipality management dashboard (`MunicipalityDashboardView`). |
| Exit condition on success | The new campaign is saved with status «Programmata» (`CampaignStatus.SCHEDULED`) when the opening date is in the future, or «Aperta» (`CampaignStatus.OPEN`) when the opening date is today, and it appears in the list of open campaigns for the citizens of that municipality. |
| Exit condition on failure | The campaign is not saved, the event changes nothing in the database, and the user is told about the errors. |
| Priority | High |
| Estimated frequency | Occasional (about 1–2 times a month per municipality) |
| Extension point | none |
| Generalization of | none |

## Main flow

| Step | Actor | Action |
|---|---|---|
| 1 | Municipality | Selects «Nuova campagna» on the management panel. |
| 2 | System | Shows the campaign creation form (`CampaignCreationFormView`) asking for: Nome Campagna (`name`), Data di Apertura (`opening_date`), Data di Chiusura (`closing_date`), Soglia Minima di Adesioni (`min_enrollments`) and Pacchetti Ammessi (`packages`). |
| 3 | Municipality | Fills in the form with the campaign name, the validity dates, the minimum number of enrollments and the admitted packages, then confirms. |
| 4 | System | Checks that the dates are consistent and that every required field is filled in and valid. |
| 5 | System | Creates and saves the campaign and shows «Campagna creata con successo». |

## I. Alternative flow: cancel before saving

| Step | Actor | Action |
|---|---|---|
| 3.a1 | Municipality | Selects «Annulla» at any time before the final confirmation. |
| 3.a2 | System | Closes the form without saving and returns to the municipality management dashboard. The use case ends. |

## II. Alternative flow: inconsistent validity dates

| Step | Actor | Action |
|---|---|---|
| 4.a1 | System | Finds that the opening date is before today, or that the closing date is before the opening date. |
| 4.a2 | System | Reports the error by highlighting the date fields and shows a warning. |
| 4.a3 | Municipality | Corrects the dates and confirms again, back to step 4 of the main flow. |

## III. Alternative flow: missing data or invalid values

| Step | Actor | Action |
|---|---|---|
| 4.b1 | System | Finds that one or more required fields are empty, or that the minimum number of enrollments is less than or equal to zero. |
| 4.b2 | System | Highlights the wrong or incomplete fields and shows an explanatory error message. |
| 4.b3 | Municipality | Enters correct data in the highlighted fields and confirms again, back to step 4 of the main flow. |

## I. Error flow: system error / save failed

| Step | Actor | Action |
|---|---|---|
| 5.a1 | System | Detects a system or database connection error while saving the campaign at step 5. |
| 5.a2 | System | Shows an error message («Impossibile salvare la campagna a causa di un errore di sistema. Riprovare più tardi»), rolls back the transaction and restores the previous state. The use case ends. |

## Notes

When the campaign is created its status is set to «Programmata» if the opening date is in the future, or to «Aperta» if the opening date is today, which makes it visible to the citizens in the mobile app at once.

## Special requirements

| ID | Text |
|---|---|
| SR_1 | The response time when confirming (steps 4 and 5) meets the performance requirement: an answer within 30 seconds (`RNF_PE_1`). |
| SR_2 | The form is used from the web app and needs no more than one hour of training. |

## Notes of the translation (issue #14)

- The municipality logs in only in the web app; the Android app is for citizens.
- The test plan (`C10_TP.pdf` 9.4) adds two checks that the use case does not list: a name of at most 255 characters (the `Campaign.name` column) and packages chosen only among those of `get_available_packages()`. Both are reported as in flow III.
- «Today» is the date in the Europe/Rome time zone (`docs/conventions.md` 3.3).
