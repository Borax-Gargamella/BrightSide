# Knowledge base

Content for the assistant (`UC_AI_1`) and the scripts that index it into PostgreSQL with pgvector.
Content must not recommend installers, brands or products (`RNF_AF_5`).

The content is written in Italian, because the assistant answers citizens in Italian (`RNF_US_4`).
It is static: it changes only with a new release of the backend.

## Files

| Path | What it is | Loaded into |
|---|---|---|
| `contenuti/*.md` | One Markdown file per content (guide or explanation) | `KnowledgeBaseContent` (`title`, `topic`, `text`) |
| `faq.yaml` | Static FAQ shown when the assistant is not available (`RNF_AF_7`) | `StaticFaq` (`question`, `answer`) |
| `contatti.yaml` | Public offices suggested for out-of-scope questions (`RF_AI_6`) | `OfficeContact` (`office`, `email`, `phone`) |
| `kb/*.md`, `kb/imgs/` | The official documents the assistant answers from, cleaned and reduced to the parts it needs (generated, do not edit) | the knowledge base index |
| `kb_sources.yaml` | Source metadata of every official document: title, URL, parts to index, status, licence, review, optional note | the knowledge base index |
| `kb_scope.yaml` | Cleanup rules of every official document: parts kept, parts dropped, noise, exclusion, each with its reason | `flask kb prepare` |

## Official documents (`kb/`)

`kb/` is generated from the original documents (OCR Markdown files and their images, kept outside the repository) by:

```
cd src/backend
flask --app app kb prepare <originals>/ingestion ../knowledge_base/kb \n    --add-source <added originals>/ingestion --report <report.md>
```

For every document the command normalizes the OCR artefacts, keeps the parts `kb_scope.yaml` selects, copies only the images the kept parts reference and validates the result; it exits with 1 when a rule matches nothing, an image is missing or a blocking issue is found. A document whose entry has `exclude` is not written. Running it twice gives the same files.

The original documents are in two folders with the same layout (`fonti/`, `ingestion/`): the first copy (`KB_SOURCE_DIR`) and the documents added after it (`KB_ADDED_SOURCE_DIR`), passed with `--add-source`. A file name may be in only one of them; the images of a document are taken from its own folder.

To change what a document contributes, edit its rules in `kb_scope.yaml` (every rule cites the parts to index of `kb_sources.yaml`, a dated decision of the product owner or `rumore: …`) and run the command again; never edit `kb/` by hand.

## Content files (`contenuti/`)

One file per content. File name: lowercase words separated by hyphens, prefixed by the topic, e.g. `cer-cos-e.md`.

Each file starts with a YAML front matter, followed by the text:

```markdown
---
titolo: Cos'è una comunità energetica rinnovabile (CER)
argomento: CER
---

Testo in italiano semplice, a paragrafi brevi.

Fonti:
- Ente, titolo della pagina o della norma, https://...
```

| Field | Required | Values |
|---|---|---|
| `titolo` | yes | Short title, used as the cited source in the assistant's answers |
| `argomento` | yes | One of: `fotovoltaico`, `batterie`, `incentivi`, `CER`, `basso ISEE`, `procedure`, `campi` |

Rules for the text:

- Plain Italian, no jargon; a technical term is explained the first time it appears (`RNF_US_4`).
- No installer, brand or product names and no personalised numbers such as kWp, payback times or amounts for a family (`RNF_AF_5`). General rules set by law (e.g. a tax deduction rate or an ISEE threshold) are allowed, always with their source.
- For any personalised estimate, refer the citizen to the energy sheet ("scheda energetica").
- The text ends with a `Fonti:` list. Two kinds of source are allowed:
  - for facts about energy, incentives, laws and public services: public body or law, title, link;
  - for how the app works (`procedure` and `campi` contents): the BrightSide RAD, with the requirement or scenario IDs (e.g. `RF_GCI_1`, `SC_GCI_1`), and no link, because the RAD is not public.
- `procedure` contents describe the app's steps; `campi` contents describe one form field each: meaning, expected format, where to find the value.
- Keep a content under about 1,500 characters when possible: longer texts are split by paragraph when indexed.

## `faq.yaml`

A list of questions and answers, at least 10:

```yaml
- domanda: Che cos'è BrightSide?
  risposta: ...
```

## `contatti.yaml`

A list of public offices:

```yaml
- ente: Comune di Nola
  ufficio: Ufficio Relazioni con il Pubblico
  email: ...
  pec: ...
  telefono: ...
  fonte: https://...
```

`ente`, `ufficio`, `email` and `telefono` are required (they become `OfficeContact.office`, `email`, `phone`); `pec` is optional.
Only public office details taken from the official website (`fonte`), never personal data.
