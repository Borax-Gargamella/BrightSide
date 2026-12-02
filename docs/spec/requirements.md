# Requirements

Functional (RF) and non-functional (RNF) requirements of BrightSide, translated from the RAD (`C10_RAD`, sections 3.2 and 3.3, version 0.50, file of 30/11/2026). IDs, order and priorities are exactly as in the RAD; the text is an English translation with the names of `docs/conventions.md` section 2. The RAD has no traceability matrix, so the "UC / SC" column is added here: it links a requirement to the use case or scenario with the same code, and the `RF_AI_*` requirements to `UC_AI_1`, `SC_AI_2` and `SC_AI_4`, of which the RAD says `SC_AI_2` and `SC_AI_4` are examples of the flow of `UC_AI_1`.

A change here must match the delivered RAD and goes through a pull request that lists it with its reason (`docs/spec/README.md`).

## Summary

|  | High | Medium | Low | Total |
|---|---|---|---|---|
| RF | 31 | 13 | 2 | 46 |
| RNF | 20 | 16 | 2 | 38 |

## Actors (RAD 3.2)

| Actor | Role |
|---|---|
| Citizen | Enters the property data, consumption and ISEE band, computes the type of system, compares the payback time with and without batteries and joins municipal campaigns. |
| Municipality | Registered by the Region, which enters its data and generates its credentials, sent by certified e-mail (PEC). Creates and manages campaigns, sets the REC (CER) parameters, approves the lots and monitors the enrollments on a map. |
| Installer | Views lots and campaigns in its operating area, submits and edits offers and takes on customers. |
| Region | Manages the municipalities and installers of its territory, generates their credentials and sends them by PEC. |
| Admin | Manages the regional profiles, generates their credentials and sends them by PEC. |
| PVGIS API | External service that returns solar radiation data and an estimate of the photovoltaic production, used for the energy needs and the payback time. |
| Map Service API | External service for geolocating properties and showing enrollments, lots and campaigns on a map. |
| E-mail / SMTP Service API | External service that sends notifications to users, for example when a campaign is cancelled. |
| LLM Service API | External service that provides the language model the Assistant uses to answer the citizens' questions from the knowledge base. |

## Functional requirements

### RF_GU: User Management (RAD 3.2.1)

| ID | Name | Description | Actors | Priority | UC / SC |
|---|---|---|---|---|---|
| RF_GU_1 | Login | The system will let every type of user (citizen, municipality, installer, region and admin) log in with their credentials. | User | High | – |
| RF_GU_2 | Change Credentials | The system will let municipalities, regions and installers change their credentials only by asking the actor of the level above. | Municipality, Region, Installer | High | – |
| RF_GU_3 | Edit Profile | The system will let municipalities, regions and installers edit their profile only by asking the actor of the level above. | Municipality, Region, Installer | High | – |
| RF_GU_4 | Logout | The system will let logged-in users log out. | User | High | – |

### RF_GA: Admin Management (RAD 3.2.2)

| ID | Name | Description | Actors | Priority | UC / SC |
|---|---|---|---|---|---|
| RF_GA_1 | Generate Region Credentials | The system will let the admin generate the credentials of a region. | Admin | High | – |
| RF_GA_2 | Edit Region Profile | The system will let the admin edit and customise the profile of a region. | Admin | High | – |

### RF_GCI: Citizen Management (RAD 3.2.3)

| ID | Name | Description | Actors | Priority | UC / SC |
|---|---|---|---|---|---|
| RF_GCI_1 | Property Data Management | The system will let the citizen add, edit and remove one or more properties, recording their data (address, roof, area and contracted power). | Citizen | High | SC_GCI_1 |
| RF_GCI_2 | Annual Consumption | The system will let the citizen enter and edit the annual consumption of each of their properties. | Citizen | High | – |
| RF_GCI_3 | ISEE Band | The system will let the citizen enter their ISEE band in their personal information and update it when it expires. | Citizen | High | – |
| RF_GCI_4 | View Municipal Campaigns | The system will let the citizen view the available campaigns published by the municipalities. | Citizen | High | – |
| RF_GCI_5 | Join a Campaign | The system will let the citizen join an open campaign by choosing a package. | Citizen | High | SC_GCI_5 |
| RF_GCI_6 | Withdraw Enrollment | The system will let the citizen withdraw their enrollment until the campaign is closed. | Citizen | Medium | – |
| RF_GCI_7 | System Sizing | The system will compute, from the technical data of the home and the energy needs, which type of system the citizen needs. | Citizen | High | SC_GCI_7 |
| RF_GCI_8 | With and Without Battery | The system will let the citizen compare the payback time of solutions without a battery and with batteries of different capacities. | Citizen | Medium | – |
| RF_GCI_9 | Incentives and RECs | The system will show the citizen the incentives they are entitled to and the RECs (CER) of their area, pointing out the no-cost options for low-ISEE families. | Citizen | Medium | – |
| RF_GCI_10 | Choose an Offer | The system will let the citizen see the ranking of the offers of their lot and accept one. | Citizen | Medium | – |
| RF_GCI_11 | Change Credentials | The system will let the citizen change their credentials at any time. | Citizen | High | – |
| RF_GCI_12 | Registration | The system will let citizens register and create an account. | Citizen | High | – |
| RF_GCI_13 | Edit Profile | The system will let the citizen edit their profile data. | Citizen | High | – |
| RF_GCI_14 | Delete Citizen Account | The system will let the citizen delete their account; the profile and its data are kept for at least 30 days before they are permanently deleted. | Citizen | Medium | – |
| RF_GCI_15 | Generate Energy Sheet | The system will let the citizen generate the energy sheet of one of their properties, from the property data (RF_GCI_1) and the annual consumption (RF_GCI_2) already recorded. | Citizen | High | UC_GCI_15, SC_GCI_15 |
| RF_GCI_16 | Hourly Consumption CSV | The system will let the citizen upload a CSV file with their hourly consumption curve. | Citizen | Low | – |

### RF_GCO: Municipality Management (RAD 3.2.4)

| ID | Name | Description | Actors | Priority | UC / SC |
|---|---|---|---|---|---|
| RF_GCO_1 | Create Campaign | The system will let the municipality create a campaign. | Municipality | High | UC_GCO_1, SC_GCO_1 |
| RF_GCO_2 | Edit Campaign | The system will let the municipality edit a campaign before it opens; after that, only its closing date can be changed. | Municipality | High | – |
| RF_GCO_3 | Cancel Campaign | The system will let the municipality cancel a campaign that has not ended, notifying all its members. | Municipality | High | – |
| RF_GCO_4 | Monitor Enrollments | The system will let the municipality view the enrollments of a campaign as a list and on a map, with counts by type of enrollment, package and share of low-ISEE families, and the number of enrollments compared with the minimum threshold. | Municipality | High | SC_GCO_4 |
| RF_GCO_5 | Automatic Lot Formation | The system will show the municipality a possible grouping into lots, which the municipality must confirm. | Municipality | Medium | – |
| RF_GCO_6 | Manual Lot Management | The system will let the municipality manage the lots. | Municipality | Medium | – |
| RF_GCO_7 | REC Parameters | The system will let the municipality set the minimum and maximum parameters of a REC (CER), such as the number of producers and consumers. | Municipality | Medium | – |
| RF_GCO_8 | Grouping by Primary Substation | The system will group the members of the same campaign who share the same primary substation, even if they belong to different municipalities. | Municipality | Medium | – |
| RF_GCO_9 | Close Lot | The system will let the municipality close a lot. | Municipality | Medium | – |
| RF_GCO_10 | Publish Ranking | The system will let the municipality publish the ranking of the lots and their offers, by rules and weights set by the region outside the system. | Municipality | Low | – |

### RF_GR: Region Management (RAD 3.2.5)

| ID | Name | Description | Actors | Priority | UC / SC |
|---|---|---|---|---|---|
| RF_GR_1 | Edit Municipality Profile | The system will let the region edit and update the profile of the municipalities of its territory. | Region | High | – |
| RF_GR_2 | Change Municipality Credentials | The system will let the region change the login credentials of a municipality. | Region | High | – |
| RF_GR_3 | Delete Municipality Account | The system will let the region delete or disable the account of a municipality, keeping track of the campaigns it created. | Region | High | – |
| RF_GR_4 | Generate Installer Credentials | The system will let the region enter the data of an installer and generate its credentials, which are then sent by PEC. | Region | High | UC_GR_4, SC_GR_4 |
| RF_GR_5 | Generate Municipality Credentials | The system will let the region enter the data of a municipality and generate its credentials, which are then sent by PEC. | Region | High | – |

### RF_GI: Installer Management (RAD 3.2.6)

| ID | Name | Description | Actors | Priority | UC / SC |
|---|---|---|---|---|---|
| RF_GI_1 | View Campaigns and Lots | The system will let the installer view all the open campaigns and lots in its operating area. | Installer | High | UC_GI_1, SC_GI_1 |
| RF_GI_2 | Submit Offer | The system will let the installer submit an offer for a lot, and withdraw or edit it before the lot is closed. | Installer | Medium | UC_GI_2, SC_GI_2 |
| RF_GI_3 | Assigned Customers | The system will let the installer view the customers who accepted its offer and take them on. | Installer | Medium | – |

### RF_AI: AI Assistant (RAD 3.2.7)

| ID | Name | Description | Actors | Priority | UC / SC |
|---|---|---|---|---|---|
| RF_AI_1 | Conversation with the Assistant | The system will let the citizen open the Assistant from any screen of the app, send a question and see the answer, and ask follow-up questions in the same conversation. | Citizen | High | UC_AI_1 |
| RF_AI_2 | Informative Answers | The system will answer the citizen's questions on photovoltaics, batteries, incentives and RECs using only the content of the knowledge base and citing its sources; if the citizen states a low ISEE band, it will show the no-cost options. | Citizen | High | UC_AI_1, SC_AI_2 |
| RF_AI_3 | Suggested Path | The system will point the citizen to the section of the app where they can continue; for questions on system sizing, payback time or battery convenience it will refer to the energy sheet, without giving its own estimates. | Citizen | High | UC_AI_1, SC_AI_2 |
| RF_AI_4 | Form Help | The system will explain to the citizen the steps of a procedure of the app and, for a form field, its meaning, the expected format and where to find the value (for example on the bill). | Citizen | High | SC_AI_4 |
| RF_AI_5 | Contextual Help | The system will recognise the screen and the field from which the citizen opened the Assistant and take them into account in the answer. | Citizen | Medium | UC_AI_1, SC_AI_4 |
| RF_AI_6 | Out-of-Scope or Unanswered Questions | The system will tell the citizen when a question is out of scope or when the knowledge base does not contain the information, listing the topics it can help with and the contacts of the municipal office or the region. | Citizen | High | UC_AI_1 |

## Non-functional requirements

### RNF_US: Usability (RAD 3.3.1)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_US_1 | Interface Feedback | The system will always give the user a visual response to their actions. | Medium | High |
| RNF_US_2 | Ease of Use for Citizens | The app will let the citizen find their way without a user manual or any outside documentation. | High | High |
| RNF_US_3 | Training for Municipality and Region | Municipal and regional staff will understand the system after one hour of training or by following the official documentation. | Low | High |
| RNF_US_4 | Assistant Language | The Assistant will answer in Italian, in non-technical language and briefly (usually within 150 words), explaining technical terms the first time they appear. | Medium | High |

### RNF_AF: Reliability (RAD 3.3.2)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_AF_1 | Sensitive Information | The system will protect the users' personal data and credentials: login with e-mail and password; passwords stored only as salted hashes, never in clear text; all communication between app, web app and server over HTTPS (TLS); access to data limited by role (Citizen, Municipality, Installer, Region, Admin), so that each user sees only the data they are responsible for. | High | High |
| RNF_AF_2 | Permissions | The system will split its functions by the permissions of the type of the logged-in user. | Low | High |
| RNF_AF_3 | Failure Notifications | The system will react to failures by notifying the user with specific error messages. | Medium | Medium |
| RNF_AF_4 | Answers Grounded in the Knowledge Base | The system will make sure the Assistant uses only the content of the knowledge base; with no relevant content it will say it does not have the information. | High | High |
| RNF_AF_5 | Neutrality | The Assistant will not recommend installers, brands or products and will not give personalised figures (kWp, payback time, amounts). | Medium | High |
| RNF_AF_6 | Input Robustness | The system will reject questions that are empty, longer than 1,000 characters, offensive or that try to change the Assistant's behaviour, without affecting how it works. | Medium | Medium |
| RNF_AF_7 | Graceful Degradation | When the Assistant is unavailable, the system will show a page of static FAQs and the other functions of the app will remain usable. | Low | Medium |
| RNF_AF_8 | Accuracy | During testing, at least 90% of the answers to a reference set of 30 questions prepared by the team will be judged correct and relevant. | High | Medium |

### RNF_PE: Performance (RAD 3.3.3)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_PE_1 | Response Time | The user will get a response to their actions within 30 seconds. | Medium | High |
| RNF_PE_2 | Users | The system will support as many simultaneous users as expected in Campania. | High | Medium |
| RNF_PE_3 | Uptime | The system will guarantee an uptime of at least 90%, excluding maintenance hours and exceptional cases. | Medium | Low |
| RNF_PE_4 | Assistant Response Time | The user will get the Assistant's complete answer within 10 seconds in 90% of the requests. | Medium | Medium |

### RNF_SU: Supportability (RAD 3.3.4)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_SU_1 | Extensibility | The system will be built to be easy to extend, allowing additions or changes without compromising its integrity. | High | Medium |
| RNF_SU_2 | Maintainability | The system will be built to be easy to improve and maintain. | High | Medium |

### RNF_IM: Implementation (RAD 3.3.5)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_IM_1 | Mobile App | The system will provide a mobile app for citizens. | High | High |
| RNF_IM_2 | Web App | The system will provide a web app for municipalities, regions, installers and the admin. | High | High |
| RNF_IM_3 | Test Cases | Testing will cover every use case with unit tests, using the Category Partition method to identify parameters, partitions and outcomes. | Medium | Medium |
| RNF_IM_4 | Maintainability Constraints | The system will follow IEEE and ISO/IEC standards, with readable and modular code, complete documentation and easy maintenance. | Medium | Medium |
| RNF_IM_5 | RAG Architecture | The Assistant will use a RAG architecture: it will retrieve the relevant content from the knowledge base and give it to the language model as the only reference for the answer. | High | High |

### RNF_IN: Interfaces (RAD 3.3.6)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_IN_1 | Maps | The system will use an external map service for geographic views. | Medium | High |
| RNF_IN_2 | Database | The system will use a database to manage, persist and synchronise its data. | Medium | High |
| RNF_IN_3 | PVGIS | The system will use the PVGIS APIs to get geographic data and estimate the photovoltaic production. | High | Medium |
| RNF_IN_4 | LLM Service | The system will use an external language model (LLM) service through an API, behind an interface that allows changing provider without changing the rest of the system. | Medium | Medium |

### RNF_OP: Operability (RAD 3.3.7)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_OP_1 | Regional Management | The system will let the region manage the accounts of the municipalities of its territory and of the installers. | Medium | High |
| RNF_OP_2 | System Management | The system will be managed by a dedicated administrator, for maintenance and troubleshooting. | Medium | High |
| RNF_OP_3 | Usage Limit | The system will let each citizen send the Assistant at most 30 questions per hour. | Low | Medium |

### RNF_PA: Packaging (RAD 3.3.8)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_PA_1 | Mobile App (Android) | The system will provide an app for devices with Android 12 or later. | High | High |
| RNF_PA_2 | Web App | The system will provide a web app for every device with a browser. | High | High |
| RNF_PA_3 | Mobile App (iOS) | The system will provide an app for iOS devices. | High | Low |

### RNF_LE: Legal (RAD 3.3.9)

| ID | Name | Description | Difficulty | Priority |
|---|---|---|---|---|
| RNF_LE_1 | Free Code | The source code of the app and the web app will be released under an open source licence (MIT/GPL), so that it can be reused, checked and publicly inspected. | Medium | Medium |
| RNF_LE_2 | Data Protection | The system will keep the users' personal data confidential and secure while they are collected, processed and stored, as required by the GDPR (Regulation (EU) 2016/679), using strong encryption. | Medium | Medium |
| RNF_LE_3 | Transparency | The system will be fully transparent, giving users clear and accessible information on the progress of the work. | Medium | Medium |
| RNF_LE_4 | Transparency on AI | When the Assistant is opened, the system will tell the citizen that they are talking to an AI system and that the answers are for information only, as required by Regulation (EU) 2024/1689. | Low | High |
| RNF_LE_5 | Personal Data and the Assistant | The Assistant will not access the profile data and will not send identifying data to the language model provider; the citizen will be asked not to enter personal data in their questions. | Medium | High |
