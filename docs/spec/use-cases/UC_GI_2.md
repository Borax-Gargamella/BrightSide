# UC_GI_2 · Offer Submission

Source: RAD 3.4.2.6 (`C10_RAD.docx`, "v2 Arancione" of 30/11/2026, version 0.1 of 14/11/2026, author Lorenzo Crispo), translated with the names of `docs/conventions.md` section 2.
Italian text the user sees (button labels, messages) is kept in Italian.

| Item | Value |
|---|---|
| ID | UC_GI_2 |
| Name | Offer Submission («Presentazione Offerta») |
| Requirement | RF_GI_2 |
| Description | An installer submits an economic and technical offer for an open lot: the price per kWp of each requested package, the years of warranty and the installation time, before the offer deadline. |
| Primary actor | Installer |
| Secondary actors | none |
| Entry condition | The installer has logged in AND is viewing the lots of a campaign in their operating area (UC_GI_1) AND the campaign has lots open to offers. |
| Exit condition on success | The offer is saved with status «Presentata» (`OfferStatus.SUBMITTED`), linked to the lot and to the installer, and the system shows a confirmation message. |
| Exit condition on failure | The offer is not saved, the data of the system do not change, and the installer is shown an error message. |
| Priority | Medium |
| Estimated frequency | 300 a month |
| Extension point | none |
| Generalization of | none |

## Main flow

| Step | Actor | Action |
|---|---|---|
| 1 | Installer | From the list of the lots of the campaign, selects a lot and presses «Presenta offerta». |
| 2 | System | Checks that the lot is open to offers and that the installer has no offer for it yet. Shows the offer form (`OfferSubmissionFormView`) with the summary of the lot (members, total power in kWp, requested packages, offer deadline) and the fields: price per kWp of each requested package, years of warranty, installation time in days. |
| 3 | Installer | Fills in the fields and presses «Invia offerta». |
| 4 | System | Checks that every field is filled in, that the values are numbers greater than zero, and that the offer deadline has not passed. |
| 5 | System | Shows the summary of the offer (`OfferSummaryView`) and asks for confirmation, reminding that the offer can be changed or withdrawn until the deadline. |
| 6 | Installer | Presses «Conferma». |
| 7 | System | Saves the offer with status «Presentata», links it to the lot and to the installer, shows «Offerta presentata con successo» and goes back to the list of the lots, where the lot is marked «Offerta presentata». |

## I. Alternative flow: offer already submitted for the lot

| Step | Actor | Action |
|---|---|---|
| 2.a1 | System | Finds that the installer has already submitted an offer for the lot and shows «Hai già presentato un'offerta per questo lotto. Puoi modificarla o ritirarla fino alla chiusura», with the summary of the offer and the buttons «Modifica» and «Ritira». The use case ends. |

## II. Alternative flow: missing or invalid data

| Step | Actor | Action |
|---|---|---|
| 4.a1 | System | Finds that one or more fields are empty, not numbers, or less than or equal to zero. |
| 4.a2 | System | Highlights the wrong fields and shows an explanatory message, keeping the correct data already entered. |
| 4.a3 | Installer | Corrects the fields and presses «Invia offerta» again. The flow goes back to step 4. |

## III. Alternative flow: cancel

| Step | Actor | Action |
|---|---|---|
| 6.a1 | Installer | Presses «Annulla» instead of «Conferma», or at any time while filling in the form. |
| 6.a2 | System | Closes the form without saving and goes back to the list of the lots. The use case ends. |

## I. Error flow: lot no longer open to offers

| Step | Actor | Action |
|---|---|---|
| 2.b1 | System | Finds that the selected lot is no longer open to offers (deadline passed, or lot closed by the municipality) and shows «Il termine per la presentazione delle offerte è scaduto». The use case ends. |

## II. Error flow: deadline passed while filling in the form

| Step | Actor | Action |
|---|---|---|
| 4.b1 | System | Finds that the offer deadline passed while the installer was filling in the form, does not save the offer and shows «Il termine per la presentazione delle offerte è scaduto». The use case ends. |

## III. Error flow: save failed

| Step | Actor | Action |
|---|---|---|
| 7.a1 | System | Cannot save the offer because of a failure, shows «Impossibile salvare l'offerta, riprovare più tardi» and does not change the data. The use case ends. |

## Notes

- An installer can submit at most one offer per lot; editing and withdrawing are reached from the offer already submitted.
- The offer is not visible to the other installers or to the citizens until the ranking is published.

## Special requirements

| ID | Text |
|---|---|
| SR_1 | Only installers approved by the Region can submit offers, and only for lots in their operating area (`RNF_AF_2`). |

## Notes of the translation (issue #47)

- **One price per kWp.** The RAD asks for a price per kWp of each requested package, but the entity `Offer` has a single `price_per_kwp` (`docs/conventions.md` 2.2) and issue #47, written by the PMs, uses that single field. The implementation and `cp_UC_GI_2.md` follow the issue; the RAD needs aligning (TODO in `docs/conventions.md` 2.2).
- **Deadline.** The offer deadline (`Lot.offers_closing_date`) is a date: offers are accepted until the end of that day, in the Europe/Rome time zone (`docs/conventions.md` 3.3).
- **Errors.** Missing or invalid data → `InvalidDataError` (400) with the fields. Deadline passed at step 4 → `ConflictError` (409) with the message of 4.b1 (issue #47). Save failed → `DataPersistenceError` (500) with the message of 7.a1.
- **Methods.** The use case has no sequence diagram; the names come from issue #47: `OfferSubmissionService.start_offer_submission(installer_id, lot_id)` (step 2), `OfferSubmissionService.submit_offer(installer_id, lot_id, offer_data)` (steps 4–7, the summary of step 5 is shown by the web app before the call), `OfferValidator.validate_offer(offer_data, lot, now)` (step 4).
