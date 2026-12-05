# Category partition · UC_GI_2 Offer Submission

**RF_GI_2: Presentazione Offerta – author LC.** Source: test plan `C10_TP.docx` ("v2 Arancione", 01/12/2026) section 9.7, the category partition approved on Trello (TR72), translated with the names of `docs/conventions.md` section 2 and of issue #47.

## Method to test

- `OfferSubmissionService.start_offer_submission(installer_id, lot_id)`: step 2 (lot open, offer already submitted).
- `OfferSubmissionService.submit_offer(installer_id, lot_id, offer_data)`: steps 4–7. It calls `OfferValidator.validate_offer(offer_data, lot, now)` for step 4, then saves through `InstallerDAO`.
- `offer_data`: `price_per_kwp` (€ per kWp), `warranty_years` (years), `installation_days` (days).

## Categories, choices and constraints

### Parameter `lot_id` (selected lot)

| Category | Choices |
|---|---|
| Lot status [SL] | 1. Offer deadline passed (`offers_closing_date` before today) [error]<br>2. Lot closed by the municipality (`LotStatus.CLOSED`) [error]<br>3. Lot open to offers (`LotStatus.OPEN`, deadline not passed) [property SL_OK] |
| Existing offer [OE] | 1. The installer already has an offer for the lot (one per lot and installer) [if SL_OK] [single]<br>2. No offer of the installer for the lot [if SL_OK] [property OE_OK] |

### Parameter `price_per_kwp` (price per kWp)

| Category | Choices |
|---|---|
| Validity [PR] | 1. Empty [error]<br>2. Not a number [error]<br>3. ≤ 0 [error]<br>4. Number > 0 [property PR_OK] |

### Parameter `warranty_years` (years of warranty)

| Category | Choices |
|---|---|
| Validity [GA] | 1. Empty or not a number [error]<br>2. ≤ 0 [error]<br>3. Whole number > 0 [property GA_OK] |

### Parameter `installation_days` (installation time in days)

| Category | Choices |
|---|---|
| Validity [TP] | 1. Empty or not a number [error]<br>2. ≤ 0 [error]<br>3. Whole number > 0 [property TP_OK] |

### System condition: offer deadline when the form is sent

| Category | Choices |
|---|---|
| Deadline while filling in [CH] | 1. Deadline passed between opening the form and sending it [single] [error]<br>2. Deadline not passed [property CH_OK] |

### User condition: command on the summary

| Category | Choices |
|---|---|
| Installer's choice [CM] | 1. «Annulla» [if CH_OK] [single]<br>2. «Conferma» [if CH_OK] [property CM_OK] |

### System condition: database

| Category | Choices |
|---|---|
| Save [DB] | 1. Error while saving the offer (`DataPersistenceError`) [if CM_OK] [single] [error]<br>2. Save succeeded [if CM_OK] [property DB_OK] |

## Notes

- **Preconditions**: the installer «Fotovoltaica Vesuviana S.r.l.» (approved by the Region, operating area Province of Naples) has logged in and views the lots of «Ottaviano Solare 2027» (UC_GI_1). «Lotto 2» (12 members, 54 kWp, packages «Solo impianto» and «Impianto + batteria», offer deadline 20/03/2027) is open; «Lotto 3» was closed by the municipality. The database holds N offers.
- **Test data**: «Lotto 3» is not in `seed.py` yet; the tests of `start_offer_submission` add it (issue #47, part 1).
- **Today**: simulated in the tests, 10/03/2027 unless the frame says otherwise. The deadline ends at the end of the day, Europe/Rome time.
- **One price per kWp (change from the test plan)**: the test plan has `prices`, a map package → price, as in the RAD. Issue #47 and the entity `Offer` have a single `price_per_kwp`, so PR1–PR3 are on that field and frames TC_GI_2_4–6 use one value. The IDs of the frames are unchanged.
- **Errors**: missing or invalid data → `InvalidDataError` (400) with the fields in `fields`, all at once. Deadline passed when sending (4.b1) → `ConflictError` (409) with «Il termine per la presentazione delle offerte è scaduto» (issue #47); the test plan had no dedicated class here. Lot no longer open at step 2 (2.b1) → the same message. Save failed → `DataPersistenceError` (500).
- **Order of the checks in `validate_offer`**: first the fields (4.a1), then the deadline (4.b1), as in the frames: TC_GI_2_11 has valid fields.
- **Existing offer**: flow alt. I is a state of the lot, not wrong data: OE1 is [single], and the result is the summary of the offer already submitted (`already_submitted: true`).
- **Cancel (TC_GI_2_12)**: handled by the web app (`OfferSummaryView`), which closes the form without calling `submit_offer`; it is checked with a widget test.
- **Outside the method**: SR_1 (only approved installers, only lots of their area) is an access check (`RNF_AF_2`), not a flow of the use case: no frame here.

## Test frames

| Test Case ID | Test frame | Concrete input | Expected result |
|---|---|---|---|
| TC_GI_2_1 | SL1 | lot: «Lotto 2» (deadline 20/03/2027); today 21/03/2027 | Wrong (error flow I): «Il termine per la presentazione delle offerte è scaduto»; form not shown (Offer records: N) |
| TC_GI_2_2 | SL2 | lot: «Lotto 3» (closed by the municipality); today 10/03/2027 | Wrong (error flow I): «Il termine per la presentazione delle offerte è scaduto»; form not shown (Offer records: N) |
| TC_GI_2_3 | SL3, OE1 | lot: «Lotto 2», with a «Presentata» offer of Fotovoltaica Vesuviana already saved | Correct (alt. flow I): «Hai già presentato un'offerta per questo lotto. Puoi modificarla o ritirarla fino alla chiusura», with the summary of the offer and «Modifica», «Ritira» (Offer records: N) |
| TC_GI_2_4 | SL3, OE2, PR1 | «Lotto 2»; price_per_kwp: empty; warranty_years: 10; installation_days: 30 | Wrong (alt. flow II): `InvalidDataError` (400) on `price_per_kwp`; correct data kept (Offer records: N) |
| TC_GI_2_5 | SL3, OE2, PR2 | «Lotto 2»; price_per_kwp: "mille"; warranty_years: 10; installation_days: 30 | Wrong (alt. flow II): `InvalidDataError` (400) on `price_per_kwp` (Offer records: N) |
| TC_GI_2_6 | SL3, OE2, PR3 | «Lotto 2»; price_per_kwp: 0; warranty_years: 10; installation_days: 30 | Wrong (alt. flow II): `InvalidDataError` (400) on `price_per_kwp` (Offer records: N) |
| TC_GI_2_7 | SL3, OE2, PR4, GA1 | «Lotto 2»; price_per_kwp: 1,400; warranty_years: empty; installation_days: 30 | Wrong (alt. flow II): `InvalidDataError` (400) on `warranty_years` (Offer records: N) |
| TC_GI_2_8 | SL3, OE2, PR4, GA2 | «Lotto 2»; price_per_kwp: 1,400; warranty_years: 0; installation_days: 30 | Wrong (alt. flow II): `InvalidDataError` (400) on `warranty_years` (Offer records: N) |
| TC_GI_2_9 | SL3, OE2, PR4, GA3, TP1 | «Lotto 2»; price_per_kwp: 1,400; warranty_years: 10; installation_days: "trenta" | Wrong (alt. flow II): `InvalidDataError` (400) on `installation_days` (Offer records: N) |
| TC_GI_2_10 | SL3, OE2, PR4, GA3, TP2 | «Lotto 2»; price_per_kwp: 1,400; warranty_years: 10; installation_days: -5 | Wrong (alt. flow II): `InvalidDataError` (400) on `installation_days` (Offer records: N) |
| TC_GI_2_11 | SL3, OE2, PR4, GA3, TP3, CH1 | «Lotto 2»; price_per_kwp: 1,400; warranty_years: 10; installation_days: 30; form opened on 20/03/2027 at 23:50, sent on 21/03/2027 at 00:05 | Wrong (error flow II): `ConflictError` (409) «Il termine per la presentazione delle offerte è scaduto»; offer not saved (Offer records: N) |
| TC_GI_2_12 | SL3, OE2, PR4, GA3, TP3, CH2, CM1 | as TC_GI_2_11, sent on 10/03/2027; command «Annulla» | Correct (alt. flow III): form closed without saving, back to the list of the lots; `submit_offer` not called (Offer records: N) |
| TC_GI_2_13 | SL3, OE2, PR4, GA3, TP3, CH2, CM2, DB1 | as TC_GI_2_12 with «Conferma»; the save fails | Wrong (error flow III): `DataPersistenceError` (500) «Impossibile salvare l'offerta, riprovare più tardi»; data unchanged (Offer records: N) |
| TC_GI_2_14 | SL3, OE2, PR4, GA3, TP3, CH2, CM2, DB2 | as TC_GI_2_12 with «Conferma» | Correct (main flow): «Offerta presentata con successo»; offer with status «Presentata» (`OfferStatus.SUBMITTED`) linked to «Lotto 2» and to the installer; the lot is marked «Offerta presentata» (Offer records: N + 1) |

## Coverage of the flows

| Flow | Frames |
|---|---|
| Main | TC_GI_2_14 |
| Alt. I · offer already submitted (2.a1) | TC_GI_2_3 |
| Alt. II · missing or invalid data (4.a1–4.a3) | TC_GI_2_4 … TC_GI_2_10 |
| Alt. III · cancel (6.a1) | TC_GI_2_12 (web app) |
| Error I · lot no longer open (2.b1) | TC_GI_2_1, TC_GI_2_2 |
| Error II · deadline passed while filling in (4.b1) | TC_GI_2_11 |
| Error III · save failed (7.a1) | TC_GI_2_13 |
