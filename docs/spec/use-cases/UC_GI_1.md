# UC_GI_1 · View Campaigns and Lots

Source: RAD 3.4.2.1 (`C10_RAD.docx`, version 0.50 of 20/11/2026; use case version 0.2 of 10/11/2026, author Stefano Oriolo), translated with the names of `docs/conventions.md` section 2.
Italian text the user sees (section names, messages) is kept in Italian.

| Item | Value |
|---|---|
| ID | UC_GI_1 |
| Name | View Campaigns and Lots («Visualizzazione Campagne e Lotti») |
| Requirement | RF_GI_1 |
| Description | The installer reads the list of the open campaigns in its operating area, optionally narrowed by a geographic filter, and the details of the lots of each campaign. |
| Primary actor | Installer |
| Secondary actors | Map service (Servizio Mappe API) |
| Entry condition | The installer has logged in (with an operating area in its profile) AND the system shows the installer's section of the web app. |
| Exit condition on success | The installer sees the list of the open campaigns in its operating area that match the filter, and the details of their lots (number of members, power in kWp, requested packages and position). |
| Exit condition on failure | The system cannot get or show the campaigns or the lots, and shows the user an error message. |
| Priority | High |
| Estimated frequency | 1,000 a month |
| Extension point | none |
| Generalization of | none |

## Main flow

| Step | Actor | Action |
|---|---|---|
| 1 | Installer | Opens the «Campagne» section of the installer's panel (`InstallerCampaignsView`) and types a geographic filter (for example a province or a municipality) to narrow the search. |
| 2 | System | Reads the operating area of the installer's profile, checks the filter and shows the open campaigns inside the area and the filter, each with its closing date and the number of available lots. |
| 3 | Installer | Selects a campaign of the list. |
| 4 | System | Shows the lots of the selected campaign (`LotDetailsView`): number of members, power in kWp, requested packages and their position on a map. |

## Alternative flow I · Filter invalid or outside the operating area

| Step | Actor | Action |
|---|---|---|
| 1.a1 | Installer | Types a geographic filter that is not valid, or that names a territory outside its operating area. |
| 1.a2 | System | Shows a warning that reports the error or the mismatch with the operating area, and asks to change or remove the filter. The flow goes back to step 1. |

## Alternative flow II · No active campaign in the operating area or in the filter

| Step | Actor | Action |
|---|---|---|
| 2.a1 | System | Shows a message saying that there are no active campaigns in the operating area or for the filter applied. The flow goes back to step 1. |

## Alternative flow III · Campaign without lots

| Step | Actor | Action |
|---|---|---|
| 4.a1 | System | Shows a message saying that the list of lots is not available for the chosen campaign. The flow goes back to step 3, so that another campaign can be selected. |

## Error flow I · Database connection or data retrieval error

| Step | Actor | Action |
|---|---|---|
| 2.b1 | System | Shows the error message «Impossibile connettersi al database, riprovare più tardi». The use case ends. |

## Error flow II · Map service connection error

| Step | Actor | Action |
|---|---|---|
| 4.b1 | System | Shows the error message «Impossibile connettersi al Servizio Mappe, riprovare più tardi». The use case ends. |

Notes: none. Special requirements: none.

## Notes of the translation (issue #45)

- The geographic filter is one text field, «Provincia o Comune», as in the test plan (`C10_TP.docx` 9.2) and in the UC_GI_1 mockup: a province of Campania («Avellino», «Benevento», «Caserta», «Napoli», «Salerno», also written «Provincia di Napoli»), the region («Campania»), or one of the 550 municipalities of Campania in the ISTAT list (`services/installer/campania_municipalities.py`), with or without an account in BrightSide: «Saviano» is a valid filter even if no campaign of Saviano exists (issue #45 review). «Napoli» and the other names that are both a province and a municipality are read as the province, which contains the municipality. An empty filter means the whole operating area. The page shows the installer's operating area under the title («Area operativa: Provincia di Napoli»), so that the installer knows which territory the list covers (issue #45 review).
- The operating area is `Installer.operating_area`: «Campania» for the whole region, or the name of one province (`docs/conventions.md` 2.2). It is read from the installer's profile, never sent by the client.
- Position of the lots: the coordinates of each lot are in the database (`Lot.latitude`, `Lot.longitude`), saved after the first search of the map service (SDD 3.3). The web app shows them on the map of the map service (OpenStreetMap tiles, `MapWidget`), which it downloads directly (SDD 3.3). When the map cannot be loaded, the map area shows the message of 4.b1 and the list of the lots stays on the page (UC_GI_1 mockup, page 7).
- Requested packages: each package of the lot with the number of active enrollments of the lot that chose it, for example «Solo impianto (5), Impianto + batteria (7)» (UC_GI_1 mockup, page 2; issue #45).
- The messages of 1.a2, 2.a1 and 4.a1 are in `docs/conventions.md` 4.2: the RAD gives no wording.
