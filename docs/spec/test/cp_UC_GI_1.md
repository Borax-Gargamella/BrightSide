# cp_UC_GI_1 · View Campaigns and Lots: category partition and test frames

Source: test plan `C10_TP.docx` (version 0.4 of 02/12/2026), section 9.2, Trello TR63, author SO. Requirement RF_GI_1.
Translated with the names of `docs/conventions.md` section 2. Test case IDs as in the test plan.

## Methods under test

`CampaignLotViewService.search_campaigns(installer_id, geo_filter)` for steps 1–2 and `CampaignLotViewService.get_campaign_lots(installer_id, campaign_id)` for steps 3–4. The position of the lots is the pair of coordinates saved in the database: the backend does not call `MapServiceClientInterface`, and the web app downloads the map tiles from the map service (see the notes of the translation).

The test plan names `get_campaign_lots(campaign_id)` and asks the position of the lots to the map service through `MapServiceClientInterface` (`MapServiceClient`); the notes of the translation explain why the implementation differs (issue #45, review of PR #63).

## Categories, choices and constraints

| Parameter | Category | Choices |
|---|---|---|
| `geo_filter` (Filtro Geografico) | Validity of the filter [FG] | 1. not empty and matching no province or municipality [error] · 2. empty (no filter: the whole operating area) [property FG_NONE] · 3. an existing province or municipality [property FG_OK] |
| | Inside the operating area [AA] | 1. territory outside the installer's operating area [if FG_OK] [error] · 2. territory inside the installer's operating area [if FG_OK] [property AA_OK] |
| System condition: campaigns in the database | Open campaigns [CA] | 1. no campaign with status «Aperta» (`CampaignStatus.OPEN`) in the area and the filter: none, or only «Programmata», «Chiusa» or «Annullata» [single] · 2. at least one campaign with status «Aperta» in the area and the filter [property CA_OK] |
| `campaign_id` (Campagna Selezionata) | Lots of the campaign [LT] | 1. the campaign has no lots [if CA_OK] [single] · 2. the campaign has at least one lot [if CA_OK] [property LT_OK] |
| System condition: map service (`MapServiceClientInterface`) | Map availability [MP] | 1. service unreachable or failing (`ExternalServiceError`) [if LT_OK] [single] [error] · 2. service available [if LT_OK] [property MP_OK] |
| System condition: database (Persistence) | Connection [DB] | 1. connection or data retrieval error (`DatabaseConnectionError`) [single] [error] · 2. connection up and data retrieved [property DB_OK] |

## Notes

- Preconditions: the installer «Fotovoltaica Vesuviana S.r.l.» (operating area: province of Napoli) is logged in and is in the «Campagne» section (`InstallerCampaignsView`). The database holds the campaigns «Ottaviano Solare 2027» (municipality of Ottaviano, «Aperta», closing on 28 February 2027, 3 lots), «Cicciano Solare» (municipality of Cicciano, «Aperta», closing on 20 December 2026, no lots), «Nola Energia 2027» (municipality of Nola, «Programmata») and «Battipaglia Sole» (municipality of Battipaglia, SA, «Aperta»).
- Methods: the use case has no sequence diagram: the two methods are those proposed for the control object `CampaignLotViewService` (RAD 3.4.3.3) and must be confirmed in the ODD. TC_GI_1_1 to TC_GI_1_6 call `search_campaigns`; TC_GI_1_7 to TC_GI_1_9 call `get_campaign_lots` on the campaign returned by the list.
- Operating area: it is read from the installer's profile (`Installer.operating_area`) and is not a user input. Selecting a campaign outside the area is not part of the use case (the campaign comes from the list, already filtered) and has no frame.
- Errors: a filter that is invalid or outside the area is reported with `InvalidDataError` (400, field `geo_filter`), an unreachable database with `DatabaseConnectionError` (503) and a failure of the map service with `ExternalServiceError` (503, service maps), as planned by the SDD (3.2.2, error handling).
- Database records: the use case only reads: in every frame the number of records in the database does not change. `MapServiceClientInterface` is replaced by a mock; the connection error is simulated with a DAO that raises `DatabaseConnectionError`.

## Notes of the translation (issue #45)

- Names in the code (`docs/conventions.md` 2.3, 2.5): `CampaignLotViewService.search_campaigns(installer_id, geo_filter)` and `CampaignLotViewService.get_campaign_lots(installer_id, campaign_id)`. `installer_id` is the `user_id` of the installer's token. The second method also takes the installer, so that a campaign outside the operating area gets `ForbiddenError` (403, issue #45) instead of its lots: the test plan has no frame for it (see the note above), and it is tested as `test_rf_gi_1_lots_outside_the_area_are_forbidden`.
- Filter (`docs/conventions.md` 2.2): «Salerno» (TC_GI_1_2) is both a province and a municipality, and is read as the province of Salerno, outside the province of Napoli. A municipality is one of the 550 municipalities of Campania in the ISTAT list (`services/installer/campania_municipalities.py`), with or without an account in BrightSide: «Napolii» matches neither a province nor a municipality of Campania (TC_GI_1_1), while «Saviano», a municipality of the province of Napoli with no campaign, gives an empty list as in TC_GI_1_3 (`test_rf_gi_1_a_municipality_not_in_brightside_is_a_valid_filter`). The REST API reads the filter from the query parameter `geoFilter`, and the field in `fields` is `geoFilter`; the service raises it as `geo_filter`, as in the frames below.
- Seed data (`docs/conventions.md` 7): the campaigns, municipalities and lots of the preconditions are in the seed data since issue #45. Two dates of the seed differ from the preconditions and were kept, so as not to change the data other issues rely on: «Ottaviano Solare 2027» closes on 31 March 2027 (the precondition says 28 February 2027: TC_GI_1_5 checks the date of the seed) and «Cicciano Solare» on 31 January 2027 (the precondition says 20 December 2026; no frame checks it). «Nola Energia 2027» opens on 1 March 2027, so that it stays «Programmata»; «Battipaglia Sole» is open.
- Statuses: before the list the statuses of the campaigns are brought up to date (`MunicipalityController.update_status`, SCD_GCO_1). The tests fix the date of today at 2 December 2026.
- Number of lots: «lotti disponibili» counts every lot of the campaign, open or closed (TC_GI_1_5: 3 lots, «Lotto 3» is closed).
- Position of the lots and the map service (TC_GI_1_8): the coordinates of the lots are read from the database, where they are saved after the first search of the map service (SDD 3.3, `docs/conventions.md` 1.2): `get_campaign_lots` does not call `MapServiceClientInterface`, and returns no `ExternalServiceError`. The map service is reached by the web app, which downloads the OpenStreetMap tiles (SDD 3.3: «fa eccezione la mappa, le cui tessere sono scaricate direttamente dai client»). When they cannot be loaded, the map area of `LotDetailsView` shows «Impossibile connettersi al Servizio Mappe, riprovare più tardi» and the list of the lots stays on the page (UC_GI_1 mockup, page 7). TC_GI_1_8 is therefore a widget test of the web app; the backend test of the same ID checks that the lots and their coordinates come back without any call to the map service.
- Requested packages (TC_GI_1_9): each package of the lot comes with the number of active enrollments of the lot that chose it («Lotto 2»: «Solo impianto» 5, «Impianto + batteria» 7; UC_GI_1 mockup, page 2).
- TC_GI_1_4 is simulated with a database session that raises `OperationalError`, which the DAO turns into `DatabaseConnectionError`.
- TC_GI_1_1 to TC_GI_1_9 are pytest tests of the service on the seed data (SQLite, `src/backend/tests/services/installer/`). The parts the user sees (warning, empty list, database message, lots and map, map message) are widget tests of the web app with the same IDs (`src/webapp/test/installer/`), with a mocked `InstallerGUI`.
- The messages of each case are in `docs/conventions.md` 4.2.

## Test frames

| Test case | Frame | Concrete input | Expected outcome |
|---|---|---|---|
| TC_GI_1_1 | FG1 | geo_filter: "Napolii" | Wrong (alternative flow I): a warning about the invalid filter, asking to change or remove it; no campaign shown; the flow goes back to step 1. `InvalidDataError` (400), field `geo_filter` (database records unchanged). |
| TC_GI_1_2 | FG3, AA1 | geo_filter: "Salerno" | Wrong (alternative flow I): a warning about a filter that does not match the operating area; no campaign shown; the flow goes back to step 1. `InvalidDataError` (400), field `geo_filter` (database records unchanged). |
| TC_GI_1_3 | FG3, AA2, CA1 | geo_filter: "Nola" / («Nola Energia 2027» with status «Programmata») | Right (alternative flow II): a message saying that there are no active campaigns for the filter; empty list; the flow goes back to step 1 (campaigns returned: 0; database records unchanged). |
| TC_GI_1_4 | FG3, AA2, CA2, DB1 | geo_filter: "Ottaviano" / (database unreachable) | Wrong (error flow I): message «Impossibile connettersi al database, riprovare più tardi»; the use case ends. `DatabaseConnectionError` (503) (database records unchanged). |
| TC_GI_1_5 | FG3, AA2, CA2, DB2 | geo_filter: "Ottaviano" | Right (main flow, steps 1–2): a list with only «Ottaviano Solare 2027» (closing on 28 February 2027, 3 lots available); «Battipaglia Sole» and «Nola Energia 2027» are not shown (campaigns returned: 1). |
| TC_GI_1_6 | FG2, CA2, DB2 | geo_filter: "" | Right (main flow, steps 1–2): a list with «Ottaviano Solare 2027» (3 lots) and «Cicciano Solare» (0 lots); «Battipaglia Sole» (outside the area) and «Nola Energia 2027» (not open) are left out (campaigns returned: 2). |
| TC_GI_1_7 | FG2, CA2, DB2, LT1 | geo_filter: "" / campaign_id: id of «Cicciano Solare» | Right (alternative flow III): a message saying that the list of lots is not available for the chosen campaign; the flow goes back to step 3 (lots returned: 0; database records unchanged). |
| TC_GI_1_8 | FG3, AA2, CA2, DB2, LT2, MP1 | geo_filter: "Ottaviano" / campaign_id: id of «Ottaviano Solare 2027» / (map service unreachable) | Wrong (error flow II): message «Impossibile connettersi al Servizio Mappe, riprovare più tardi»; the use case ends. `ExternalServiceError` (503, service maps) (database records unchanged). |
| TC_GI_1_9 | FG3, AA2, CA2, DB2, LT2, MP2 | geo_filter: "Ottaviano" / campaign_id: id of «Ottaviano Solare 2027» | Right (main flow, steps 3–4): the 3 lots of the campaign, with number of members, power in kWp, requested packages and position on the map (for example «Lotto 2»: 12 members, 54 kWp, «Solo impianto» and «Impianto + batteria») (lots returned: 3; database records unchanged). |
