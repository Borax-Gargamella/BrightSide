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
