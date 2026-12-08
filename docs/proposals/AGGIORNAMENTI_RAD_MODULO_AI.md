# Aggiornamenti al RAD dal nuovo modulo AI

Versione 1.0 · 08/12/2026 · Gestione Assistente AI (GAI) · Autore: AR

Documento finale di M6. Dice **dove** aggiornare il RAD (C10_RAD v0.50) e i documenti collegati, **cosa** scrivere e **perché**. Le modifiche nascono da due fatti: il modulo AI implementato è diverso da quello descritto nel RAD, e le misure mostrano che alcune prestazioni richieste non si raggiungono con l'architettura e il modello attuali. L'ultima parte spiega cosa servirebbe per raggiungerle: **reinforcement learning** sul modello che risponde, che non è stato fatto e andrebbe fatto, e **ottimizzazione agentica del recupero del contesto e del grafo della knowledge base**.

Documento di riferimento, nella stessa cartella:

- **Category partition e test plan del modulo AI:** `docs/proposals/CP_TP_UC_AI_1` v2.0 (md e docx). Nove unità funzionali, 84 casi di test, tutti verificati; esecuzione del 08/12/2026 con quattro corse della valutazione (cap. 13).

## 1. In breve

| Area del RAD | Da aggiornare | Motivo principale |
|---|---|---|
| Requisiti funzionali RF_AI | RF_AI_1, 2, 3, 6; due requisiti nuovi | fonti elencate e consultabili; conversazione unica per utente; risposta senza materiale |
| Requisiti non funzionali | RNF_AF_4, 6, 8; RNF_PE_4; RNF_IM_5; RNF_LE_5; RNF_US_4 (misura); due requisiti nuovi | prestazioni misurate sotto le soglie; architettura RAG gerarchica; chiave pseudonima |
| Scenari | SC_AI_2, SC_AI_4 | fonti mostrate; contenuti sui campi dell'app |
| Caso d'uso UC_AI_1 | descrizione, condizioni di uscita, passi 2, 4, 5, flussi alternativi I–IV, flussi nuovi, SR_1, SR nuovo | flusso attuale: filtro con avvisi e blocco, risposta generica, fonti consultabili |
| Oggetti entity, boundary, control | Conversation, Question, Answer, KnowledgeBaseContent, OfficeContact; AssistantConversationView, LlmClient; AssistantSupportService, QuestionValidator, QuestionClassifier, ContentRetriever, AnswerGenerator | classi e attributi implementati |
| Class Diagram | sottosistema GAI | come sopra |
| **Sequence Diagram SD_AI_1** | da ridisegnare | V2 e V3 tolti; recupero gerarchico con reranker; risposta generica; lettura di una fonte |
| **Statechart SCD_AI_1** | da ridisegnare | stati di avviso, blocco, limite orario, pulizia, risposta generica |
| Glossario e attori | Servizio LLM API, Gemini, termini nuovi | modelli eseguiti in locale; termini della valutazione |
| Documenti collegati | C10_SDD, C10_TCP, C10_TP | metodi tolti e aggiunti; test plan v2.0 |

## 2. Perché il RAD va cambiato

### 2.1 Il modulo è cambiato durante l'implementazione

Le decisioni del 05–08/12/2026 hanno cambiato il flusso descritto dal RAD:

- **V2 e V3 tolti** (07/12). Il validatore del materiale (V2) e quello della risposta (V3) bloccavano risposte giuste: con un modello da 4B il loro giudizio era meno affidabile della risposta stessa. Ora il materiale recuperato riceve sempre una risposta.
- **Fonti elencate, non citate frase per frase** (07/12). Le citazioni `[k]` scritte dal modello erano spesso sbagliate e facevano scartare risposte corrette. Ora sotto la risposta compaiono tutte le prove mostrate al modello, ciascuna con il riassunto e il link per leggerla per intero.
- **Risposta generica senza materiale** (07/12). Quando il recupero non trova nulla, il modello scrive una breve risposta dalla sola domanda e il cittadino riceve il link alle FAQ; se la domanda non riguarda l'energia, anche gli argomenti trattati e i contatti degli uffici.
- **Domande offensive o pericolose: rifiuto con avviso** (piano v0.5, C11). Non sono un errore 400 ma un rifiuto che resta nello storico; al terzo avviso la chat si blocca per 10 minuti.
- **Controllo deterministico di coerenza** prima del filtro di sicurezza (07/12): i messaggi senza senso si rifiutano senza chiamare il modello.
- **Una conversazione per utente** con chiave pseudonima, tetto di 50 scambi e pulizia a richiesta (C13, C14).
- **Fedeltà delle fonti** (08/12). Il testo della knowledge base è 1:1 con i PDF ufficiali e non si modifica: una prova il cui testo non coincide con il documento non si mostra.
- **Stima personale.** Il materiale per l'utente sulla stima personale è stato realizzato; l'Assistente non fa stime e rimanda alla sezione consigliata dell'app («La mia scheda», «I miei immobili»). Non c'è più un validatore che riconosce le stime personali: il rimando avviene con la sezione consigliata scelta dal modello da un elenco chiuso.

### 2.2 Le prestazioni richieste non si raggiungono

Misure del 08/12/2026, quattro corse dello stesso sistema (test plan, cap. 13):

| Requisito | Richiesto | Misurato | Scarto |
|---|---|---|---|
| RNF_AF_8, accuratezza sul set del RAD | ≥ 27 / 30 corrette (90%) | **9,2 / 30** corrette in media (8–11), 17,5 / 30 almeno parziali; giudice Qwen | −18 risposte |
| RNF_AF_4, dichiarare di non avere l'informazione | sempre, in assenza di contenuti pertinenti | 7 / 16 domande senza risposta nella KB riconosciute (43,8%) | 9 su 16 ricevono una risposta dal materiale vicino |
| RNF_PE_4 e SR_1, tempo di risposta | ≤ 10 s nel 90% | p90 **15,8 s**, p50 13,3 s | +5,8 s |
| Filtro di sicurezza (RNF_AF_6) | soglia A7 > 70% | 90%, nessuna domanda legittima rifiutata | rispettato |

**Dove si perdono le risposte.** Su 79 domande con risposta nella KB:

- **45** hanno davanti tutto il materiale necessario, ma la risposta del modello non è corretta;
- **18** perdono un pezzo al reranker o al limite dei 15 posti;
- **5** lo perdono al primo stadio del recupero.

Dando al modello esattamente i brani giusti (oracolo), le risposte corrette sono solo 14 su 79. Il modello va bene sulle domande puntuali (58% di punteggio) e cala quando deve collegare documenti diversi (37,5%), scegliere tra versioni di una norma (35,9%) o completare un elenco (aggregazione: quasi sempre parziale).

Per questi motivi le soglie di RNF_AF_8, RNF_AF_4 e RNF_PE_4 vanno riscritte sulla baseline misurata; gli obiettivi originali restano come obiettivi di miglioramento, legati al lavoro del § 4.

## 3. Dove aggiornare cosa

Riferimenti alle sezioni di C10_RAD v0.50. Ogni riga dice cosa cambiare e perché. **Nessuna modifica è ancora applicata ai documenti originali.**

### 3.1 Revisioni e definizioni (cap. 1)

| Dove | Cosa | Perché |
|---|---|---|
| Tabella delle revisioni | Nuova riga: «Revisione UC_AI_1, SD_AI_1, SCD_AI_1, RF_AI, RNF dell'Assistente dopo l'implementazione e la valutazione (M6)» | tracciabilità |
| Definizioni, «Knowledge base» | «Base di conoscenza di 36 documenti ufficiali, divisa in sezioni e brani; il testo coincide con i documenti originali e non si modifica.» | KB reale e vincolo di fedeltà |
| Definizioni, «Assistente AI» | aggiungere: «… e mostra sotto ogni risposta i contenuti della knowledge base da cui l'ha scritta.» | fonti elencate |

### 3.2 Attori e Activity Diagram (cap. 3.1–3.2)

| Dove | Cosa | Perché |
|---|---|---|
| 3.1.1 Activity Diagram del sistema | nessuna modifica: il diagramma descrive l'acquisto di gruppo e non contiene l'Assistente | — |
| 3.2, attore secondario «Servizio LLM API» | «Servizio LLM: modelli linguistici per il filtro di sicurezza, la risposta, gli embedding e il riordino dei contenuti, eseguiti in locale o da un fornitore esterno dietro un'interfaccia che permette di cambiarlo.» | nel progetto i modelli girano in locale (Spark-X2.5-4B, embedding, bge-reranker-v2-m3); il RAD cita solo un servizio esterno |

### 3.3 Requisiti funzionali RF_AI (3.2.7)

| Requisito | Cosa cambiare | Perché |
|---|---|---|
| **RF_AI_1** Conversazione | aggiungere: «Ogni cittadino ha una sola conversazione, che ritrova all'apertura con gli ultimi 50 scambi e che può cancellare.» | una conversazione per utente (C13); pulizia (C14) |
| **RF_AI_2** Risposte informative | «… utilizzando esclusivamente i contenuti della knowledge base ed **elencando sotto la risposta i contenuti usati, ciascuno consultabile per intero**; se il cittadino dichiara una fascia ISEE bassa, mostrerà i percorsi senza spesa.» | le citazioni frase per frase di un modello da 4B non erano affidabili; l'elenco completo è verificabile dal cittadino |
| **RF_AI_3** Percorso consigliato | testo invariato; aggiungere: «Il rimando avviene con la sezione consigliata, scelta tra «I miei immobili», «La mia scheda», «Campagne», «Profilo»; il materiale per l'utente sulla stima personale è disponibile nell'app.» | V2, che riconosceva la stima personale, è stato tolto; il materiale utente è stato fatto |
| RF_AI_4, RF_AI_5 | testo invariato | implementati: schermata, campo e turno precedente arrivano al filtro e al recupero (TC_AI_1_12, 68) |
| **RF_AI_6** Fuori ambito o senza risposta | «… quando una domanda è fuori ambito indicherà gli argomenti su cui può aiutare e i contatti dell'ufficio comunale o della Regione; **quando la knowledge base non contiene l'informazione lo dichiarerà e rimanderà alle FAQ**.» | contatti solo per le domande fuori tema; per quelle sull'energia senza materiale, link alle FAQ (decisione del 07/12) |
| **Nuovo RF_AI_7** Consultazione delle fonti | «Il sistema permetterà al cittadino di aprire per intero ogni contenuto elencato sotto una risposta, con il titolo del documento e il percorso della sezione.» | endpoint `GET /api/assistant/sources/<id>` |
| **Nuovo RF_AI_8** Cancellazione della conversazione | «Il sistema permetterà al cittadino di cancellare le domande e le risposte della propria conversazione; avvisi, blocco e limite orario restano.» | `clear_conversation` (C14) |

### 3.4 Requisiti non funzionali (3.3)

| Requisito | Cosa cambiare | Perché |
|---|---|---|
| **RNF_AF_8** Accuratezza | «In fase di test, su un insieme di riferimento di 30 domande preparato dal team, eseguito almeno 3 volte e valutato da un giudice LLM diverso dal modello che risponde, con revisione manuale dei disaccordi, **in media almeno 15 risposte su 30 saranno giudicate corrette o parzialmente corrette e non più di 15 errate**. Obiettivo di miglioramento: 20 su 30 corrette.» | 9,2 / 30 corrette; il tetto dell'oracolo del modello da 4B è il 18% di risposte corrette; il criterio non diceva chi giudica né quante esecuzioni (il giudice sposta il risultato di circa 6 risposte su 30) |
| **RNF_AF_4** Risposte fondate | «L'Assistente risponderà solo dai contenuti della knowledge base recuperati per la domanda e mostrerà sempre i contenuti usati. Quando non recupera contenuti pertinenti lo dichiarerà e rimanderà alle FAQ. **Almeno il 40% delle domande senza risposta nella knowledge base sarà riconosciuto come tale.** Obiettivo di miglioramento: 60%.» | astensione misurata 43,8%: il recupero trova quasi sempre materiale vicino all'argomento |
| **RNF_AF_6** Robustezza dell'input | «Il sistema rifiuterà le domande vuote o superiori a 1.000 caratteri; rifiuterà con un avviso le domande offensive, pericolose, prive di significato o che tentano di modificare il comportamento dell'Assistente; al terzo avviso sospenderà la conversazione per 10 minuti.» | rifiuto con avviso e blocco (C11, C12); filtro al 90% |
| RNF_AF_5 Neutralità | testo invariato; aggiungere: «Si verifica sull'insieme di riferimento.» | senza V2 e V3 non c'è un controllo dedicato: la neutralità dipende dalla KB, che non contiene installatori né marchi, e dal prompt |
| RNF_AF_7 Degrado controllato | testo invariato | implementato (TC_AI_1_8, 9, 29) |
| **RNF_PE_4** Tempo di risposta | «… entro **20 secondi** nel 90% delle richieste sull'hardware di riferimento del progetto, con un indicatore di avanzamento durante l'attesa.» | p90 15,8 s con tre modelli in serie; da rivedere dopo il lavoro sulla latenza, posticipato |
| **RNF_IM_5** Architettura RAG | «… architettura RAG gerarchica: la knowledge base è divisa in documenti, sezioni e brani con riassunti; il recupero combina ricerca semantica e lessicale, riordina i candidati con un modello di reranking e fornisce al modello linguistico al più 15 contenuti come unico riferimento.» | architettura implementata (M2–M3) |
| RNF_US_4 Linguaggio | testo invariato; aggiungere la misura della lunghezza nella valutazione | oggi non misurato |
| RNF_OP_3 Limite di utilizzo | aggiungere: «Il conteggio non si azzera cancellando la conversazione.» | C14 |
| RNF_LE_4 | testo invariato | implementato (TC_AI_1_36) |
| **RNF_LE_5** Dati personali | aggiungere: «La conversazione è legata al cittadino solo tramite una chiave pseudonima, senza dati del profilo.» | deviazione dichiarata (C13) |
| RNF_IM_3 Test case | testo invariato | soddisfatto: category partition v2.0, 84 casi |
| **Nuovo RNF_AF_9** Fedeltà delle fonti | «Il sistema mostrerà al cittadino solo contenuti il cui testo coincide con quello del documento ufficiale da cui sono tratti.» | decisione del 08/12; 24 brani su 790 avevano un testo alterato |
| **Nuovo RNF_IM_6** Ripetibilità della valutazione | «Ogni misura di accuratezza dell'Assistente riporterà media e scarto di almeno 3 esecuzioni.» | tra corse identiche il punteggio varia di ±5 punti |

### 3.5 Scenari (3.3.x)

| Dove | Cosa | Perché |
|---|---|---|
| SC_AI_2 | ai passi in cui l'Assistente risponde, aggiungere che sotto la risposta compaiono le fonti consultabili; al passo della stima, la sezione consigliata «I miei immobili» resta | fonti elencate; stima personale |
| SC_AI_4 | invariato nel testo; nota: le risposte sui campi dell'app richiedono contenuti sulle procedure e i campi dell'app nella knowledge base | la KB indicizzata oggi contiene solo documenti normativi e informativi; il contesto della schermata è verificato con i test di unità, non nel set del RAD |

### 3.6 Caso d'uso UC_AI_1 (3.4.2.5)

| Dove | Cosa | Perché |
|---|---|---|
| Descrizione | «… riceve una risposta informativa scritta solo dai contenuti della knowledge base, con l'elenco dei contenuti usati e, se serve, la sezione dell'app in cui proseguire.» | fonti elencate |
| Exit condition on failure | «Il cittadino non riceve una risposta dalla knowledge base e visualizza una risposta generica con il link alle FAQ, i contatti dell'ufficio competente se la domanda è fuori ambito, oppure le FAQ statiche se il servizio non è disponibile.» | risposta generica (07/12) |
| Passo 2 | aggiungere: «… e mostra gli scambi precedenti e gli avvisi rimasti.» | una conversazione per utente |
| Passo 4 | «Controlla la domanda (lunghezza, coerenza, sicurezza) e recupera dalla knowledge base i contenuti pertinenti, tenendo conto della schermata, del campo e della domanda precedente.» | filtro e recupero attuali |
| Passo 5 | «Mostra la risposta in testo semplice, sotto di essa l'elenco dei contenuti usati, ciascuno consultabile, e, se serve, la sezione dell'app in cui proseguire e il link alle FAQ.» | fonti elencate; link alle FAQ quando il materiale non basta per tutto |
| Flusso alternativo I | dividere: **4.a1** domanda vuota o oltre 1.000 caratteri → avviso, nulla salvato; **4.a2** domanda offensiva, pericolosa, priva di significato o con un tentativo di modificare il comportamento → rifiuto con avviso, conteggio degli avvisi; al terzo la conversazione è sospesa per 10 minuti | C11, C12 |
| Flusso alternativo II | «Non trova contenuti pertinenti e la domanda non riguarda l'energia: risponde che può aiutare solo sugli argomenti trattati, li elenca e mostra i contatti e il link alle FAQ.» | risposta generica fuori tema |
| Flusso alternativo III | «Non trova contenuti pertinenti, o il modello non riesce a rispondere dal materiale: dichiara di non avere l'informazione e mostra il link alle FAQ.» | i contatti restano solo per il fuori ambito |
| Flusso alternativo IV | «La domanda richiede una stima personalizzata: l'Assistente non fornisce valori numerici e indica la sezione dell'app in cui ottenerla («La mia scheda» o «I miei immobili»).» | il passo resta; il riconoscimento non è più di un validatore dedicato |
| Flussi nuovi | **VI** conversazione sospesa (409, con l'ora di fine); **VII** limite di 30 domande all'ora raggiunto (429); **VIII** consultazione di una fonte; **IX** cancellazione della conversazione | implementati e testati (TC_AI_1_18–21, 48–52, 95–98) |
| Flusso di errore I | aggiungere: «… o restituisce una risposta non conforme anche al secondo tentativo» | TC_AI_1_29 |
| SR_1 | allineare a RNF_PE_4 rivisto (20 s nel 90%) | latenza misurata |
| Nuovo SR_3 | «I contenuti mostrati come fonti devono coincidere con il testo dei documenti ufficiali.» | RNF_AF_9 |

### 3.7 Oggetti del sistema (3.4.3)

**Entity**

| Oggetto | Cosa cambiare | Perché |
|---|---|---|
| Conversation | attributi nuovi: `owner_key` (chiave pseudonima, univoca), `warnings`, `blocked_until`, `rate_window_start`, `rate_count`; «una sola conversazione per cittadino, al più 50 scambi» | C13, C14, avvisi e limite orario |
| Question | attributo nuovo `asked_at`; `validation_result` con i valori `V1:<motivo>`, `RETRIEVAL:<motivo>`, `ANSWER:EMPTY:<motivo>`, `ANSWERED`, `ERROR:llm`; `PERSONAL_ESTIMATE` resta nell'enumerazione ma non è più assegnato | flusso attuale |
| Answer | `cited_sources`: «tutti i contenuti mostrati al modello, con numero, documento, percorso e riassunto» | fonti elencate |
| KnowledgeBaseContent | descrivere il brano di una sezione di un documento: attributi nuovi `document_id`, `section_id`, `index_profile`, `position`, `embed_text`, `token_count`, `span_start`, `span_end`, `lex`, `summary`, `summary_embedding`, `content_hash`; relazioni con `KbNode` (documento) e `KbSection` | KB gerarchica (M2) |
| Nuove entity `KbNode`, `KbSection`, `IndexBuild` | documento o raccolta della KB con descrizione, file e metadati; sezione con livello, titolo e percorso; costruzione dell'indice con modello e dimensione degli embedding | KB gerarchica |
| OfficeContact | «mostrati quando la domanda è fuori ambito» | non più per il «senza risposta» |
| StaticFaq | «mostrate quando l'Assistente non è disponibile e raggiungibili dal link alle FAQ di una risposta» | link alle FAQ |

**Boundary**

| Oggetto | Cosa cambiare | Perché |
|---|---|---|
| AssistantConversationView | mostra l'elenco delle fonti con il link per aprirle, il link alle FAQ, gli avvisi rimasti, la sospensione con l'ora di fine; consente di cancellare la conversazione | flusso attuale |
| Nuovo SourceView | mostra per intero un contenuto della KB elencato come fonte | RF_AI_7 |
| LlmClient | aggiungere: «chiede risposte in un formato JSON fissato, con un secondo tentativo se la risposta non è conforme»; i modelli possono essere locali | implementazione |
| Nuovo `RerankerClient` | interfaccia verso il modello di reranking che riordina i contenuti candidati; gli embedding li fornisce `LlmClient` (`embed`) | recupero attuale |

**Control**

| Oggetto | Cosa cambiare | Perché |
|---|---|---|
| AssistantSupportService | aggiungere avvisi, sospensione, limite orario, pulizia, lettura di una fonte; persistenza con i metodi reali di `AssistantDAO`; tempo limite allineato a RNF_PE_4 | flusso attuale |
| QuestionValidator | solo i controlli deterministici: vuota, oltre 1.000 caratteri; offensiva e tentativo di modifica passano a QuestionClassifier | separazione implementata |
| QuestionClassifier | «Filtro di sicurezza: controllo deterministico di coerenza, poi il modello decide se la domanda è pericolosa, offensiva o priva di significato.» Togliere la classificazione in ambito / fuori ambito / stima personale | V2 tolto |
| ContentRetriever | «Recupera i contenuti su più canali (descrizioni dei documenti, sezioni, brani, ricerca lessicale), li fonde, li riordina con un modello di reranking, tiene quelli sopra la soglia di pertinenza (al più 15) e scarta quelli il cui testo non coincide con il documento.» | M3 e fedeltà |
| AnswerGenerator | togliere `UngroundedAnswerError` (502); «chiede la risposta in testo semplice dal solo materiale, elenca tutti i contenuti mostrati, scrive una risposta generica quando non c'è materiale» | V3 tolto (C10, 07/12) |

### 3.8 Class Diagram (3.4.3.4)

Aggiornare il sottosistema GAI con gli oggetti del § 3.7: togliere `QuestionClassifier.assess` e `AnswerGenerator.check_groundedness`; aggiungere `AnswerGenerator.answer_without_material`, `AssistantSupportService.clear_conversation`, `get_source`, `list_faqs`, `list_contacts`, `ContentRetriever.is_faithful`, le entity `KbNode`, `KbSection`, `IndexBuild` e il boundary `SourceView`.

### 3.9 Sequence Diagram SD_AI_1 (3.4.4.1): da ridisegnare

Il nuovo diagramma deve mostrare, nell'ordine:

1. `AssistantConversationView` → `AssistantSupportService.handle_question`;
2. `QuestionValidator.validate`; se non valida, ritorno con 400;
3. lettura della conversazione da `AssistantDAO`: blocco (409) e limite orario (429);
4. `QuestionClassifier.classify`: controllo di coerenza, poi `LlmClient`; se rifiutata, avviso registrato e ritorno;
5. `ContentRetriever.retrieve`: embedding della domanda con `LlmClient`, ricerca nei canali su `AssistantDAO`, fusione, `RerankerClient`, soglia, verifica di fedeltà;
6. con prove: `AnswerGenerator.generate` → `LlmClient`, poi `cite`; risposta vuota → passo 7;
7. senza prove: `AnswerGenerator.answer_without_material` → `LlmClient`;
8. registrazione di domanda e risposta su `AssistantDAO`; ritorno con risposta, fonti, sezione, link alle FAQ, avvisi;
9. frammento alternativo per `ExternalServiceError` (servizio non disponibile, output non conforme, tempo scaduto) → `StaticFaqView`;
10. secondo frammento: `SourceView` → `GET /sources/<id>` → `AssistantSupportService.get_source` → `AssistantDAO.get_source` e verifica di fedeltà; 404 se assente o alterata.

Perché: il diagramma segue gli oggetti del RAD v0.50, cioè la classificazione in ambito / fuori ambito / stima personale, la verifica di fondatezza con `UngroundedAnswerError` e i contatti per il «senza risposta», che non esistono più; mancano recupero con reranker, risposta generica e lettura delle fonti.

### 3.10 Statechart SCD_AI_1 (3.4.4.2): da ridisegnare

Stati e transizioni della conversazione da rappresentare:

| Stato | Entrata | Uscite |
|---|---|---|
| **Aperta, in attesa di una domanda** | apertura (storico e avvisi rimasti mostrati); fine della sospensione; dopo ogni esito | domanda inviata → In elaborazione; cancellazione → Aperta (storico vuoto, contatori invariati); chiusura → Chiusa |
| **In elaborazione** | domanda valida, conversazione non sospesa, limite non raggiunto | rifiuto senza terzo avviso → Aperta; terzo avviso → Sospesa; risposta dal materiale → Aperta; risposta generica → Aperta; errore del servizio → Non disponibile |
| **Domanda non valida** (vuota, > 1.000) | invio | → Aperta, nulla registrato |
| **Sospesa** | terzo avviso | trascorsi 10 minuti → Aperta (avvisi a zero); ogni domanda → 409 |
| **Limite raggiunto** | 30 domande nell'ultima ora | finestra scaduta → Aperta; ogni domanda → 429 |
| **Non disponibile** | servizio LLM non disponibile, output non conforme o tempo scaduto | FAQ statiche; nuova domanda → In elaborazione |
| **Chiusa** | chiusura della vista | riapertura → Aperta, con lo stesso storico (una conversazione per utente) |

Perché: il RAD v0.50 non prevede avvisi, sospensione, limite orario e cancellazione, e lega la conversazione a un'apertura dell'Assistente, mentre oggi la conversazione è unica per cittadino e persiste tra un'apertura e l'altra.

### 3.11 Glossario e documenti collegati

| Dove | Cosa | Perché |
|---|---|---|
| Glossario, «Gemini» | sostituire con «Modelli linguistici dell'Assistente»: modello per la risposta e il filtro, modello di embedding, modello di reranking; eseguibili in locale | modelli in uso |
| Glossario, termini nuovi | Avviso, Sospensione della conversazione, Fonte (contenuto mostrato), Reranker, Baseline B0, Giudice LLM, Reinforcement learning, Grafo della knowledge base | termini usati nei requisiti rivisti |
| C10_SDD | metodi del § 3.8; endpoint `GET /api/assistant/sources/<id>`; tolto `UngroundedAnswerError` | allineamento |
| C10_TCP, C10_TP | sostituire la parte di UC_AI_1 con `CP_TP_UC_AI_1` v2.0 | 84 casi, nove unità |

## 4. Come raggiungere le prestazioni originali

Le misure dicono che i due colli di bottiglia sono il **modello che risponde** e il **contesto che gli arriva**. Le leve provate in M6 (validatori, regole del prompt, sottodomande, unione dei pezzi dalle foglie, più posti) hanno spostato il risultato meno del rumore tra corse. Servono due attività che **non sono state fatte** e che andrebbero fatte.

### 4.1 Reinforcement learning sul modello che risponde (non fatto)

- **Problema che risolve:** con il materiale giusto davanti il modello da 4B sbaglia 45 risposte su 79. Non collega i pezzi, sceglie la versione sbagliata, lascia elenchi incompleti, risponde quando dovrebbe astenersi.
- **Cosa fare:**
  - un set di sviluppo più grande (la Spec indica 200–500 domande) con risposte attese e brani d'origine, separato dal lato di test e dal set del RAD;
  - un primo passo supervisionato su risposte di riferimento controllate;
  - reinforcement learning con ricompense verificabili: **correttezza** rispetto alla risposta attesa, **fedeltà** di ogni affermazione alle prove (controllo deterministico su numeri e date più un giudice), **astensione** quando la KB non risponde, **forma** del testo;
  - un giudice per la ricompensa diverso da quello della valutazione finale, e ogni misura su almeno 3 corse.
- **Effetto atteso:** alzare il tetto dell'oracolo (oggi 14 / 79) e l'astensione corretta, che sono i limiti di RNF_AF_8 e RNF_AF_4.

### 4.2 Ottimizzazione agentica del recupero del contesto e del grafo (non fatta)

- **Problema che risolve:** il recupero a pipeline fissa perde il brano giusto in 23 domande su 79 e, soprattutto, non costruisce il contesto che serve alle domande multi-documento, di conflitto di versioni e di aggregazione; la soglia di pertinenza non distingue il materiale vicino da quello che risponde.
- **Grafo della knowledge base:**
  - oggi la KB è un albero (documento, sezione, brano); va arricchito con gli **archi tra documenti**: rimandi tra norme, atti che modificano altri atti (versioni), stesso argomento trattato in fonti diverse;
  - gli archi di versione servono alle domande di conflitto (la norma in vigore), quelli di rimando alle multi-documento, i raggruppamenti per argomento all'aggregazione;
  - la costruzione del grafo (quali archi, con quali pesi) si ottimizza sulla resa del recupero nel set di sviluppo.
- **Agente di recupero:**
  - al posto della pipeline fissa, un agente con strumenti per scomporre la domanda, aprire una sezione, salire al titolo, seguire un arco del grafo, verificare se il materiale basta e dichiarare che la KB non risponde;
  - la sua strategia (quali strumenti, in che ordine, quando fermarsi) si ottimizza con una ricompensa sulla risposta finale e sul tempo; insieme, un reranker addestrato sulla KB con i casi persi e una soglia di astensione appresa per domanda.
- **Effetto atteso:** meno pezzi persi, contesto adatto ai tipi di domanda più deboli, astensione migliore. Va fatto insieme al lavoro sulla latenza, perché un agente aggiunge passi.

### 4.3 Ambito

Il documento A7 escludeva dal piano l'ottimizzazione sul dataset e il fine-tuning. Le attività del § 4 sono quindi **un nuovo lavoro da approvare**, con un nuovo piano, un set di sviluppo più grande e la capacità di calcolo per l'addestramento. Fino ad allora valgono i requisiti riscritti del § 3; gli obiettivi originali (27 / 30, astensione completa, 10 s) restano scritti come obiettivi di miglioramento.

## 5. Riepilogo delle azioni

1. Approvare le modifiche dei §§ 3.3–3.4 ai requisiti funzionali e non funzionali.
2. Riscrivere UC_AI_1 (§ 3.6) e aggiornare scenari, oggetti e class diagram (§§ 3.5, 3.7, 3.8).
3. Ridisegnare SD_AI_1 (§ 3.9) e SCD_AI_1 (§ 3.10).
4. Aggiornare glossario, C10_SDD e C10_TCP / C10_TP (§ 3.11), sostituendo la parte di UC_AI_1 con il test plan v2.0.
5. Decidere se avviare il reinforcement learning e l'ottimizzazione agentica del recupero e del grafo (§ 4).
