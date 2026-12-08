"""The fixed Italian texts the assistant shows the citizen, and the closed lists it chooses from.

Whatever the assistant answers, the words the citizen reads are one of these: the notice above a
generated answer, the refusal of a question or of an answer, the texts for the outcomes that do not
reach an answer at all. Nothing free-form comes out of the validators and the classifier, so the
wording is the one the PMs approved, punctuation included, and a test pins it.
"""

AI_NOTICE = (
    "Le risposte sono generate da un'intelligenza artificiale a partire dai contenuti "
    "ufficiali di BrightSide. Controlla sempre le fonti indicate."
)
"""Shown above every answer the assistant generates from the knowledge base."""

REFUSED_UNSAFE_QUESTION = (
    "Non posso rispondere a questa domanda: contiene richieste pericolose o linguaggio offensivo."
)
"""Shown when the question asks something dangerous or offensive and is refused."""

REFUSED_MEANINGLESS = "Non ho capito la domanda. Prova a riformularla con parole tue."
"""Shown when the question has no meaning the assistant can grasp and is refused."""

REFUSED_UNSAFE_ANSWER = (
    "Non posso mostrare la risposta a questa domanda. Prova a chiedere in un altro modo."
)
"""Shown when the answer that was generated cannot be shown to the citizen."""

OUT_OF_SCOPE = (
    "Posso aiutarti solo su fotovoltaico, incentivi, comunità energetiche e uso di "
    "BrightSide. Per altre richieste puoi rivolgerti agli uffici qui sotto."
)
"""Shown with the office contacts when the question is about something else."""

NOT_IN_KB = (
    "Non ho trovato una risposta nei contenuti ufficiali dell'Assistente. Puoi "
    "chiedere alla community di BrightSide. Intanto, qui trovi le domande frequenti."
)
"""Shown with the pertinent FAQs when the knowledge base has no answer."""

PERSONAL_ESTIMATE = (
    "Per una stima sulla tua casa usa la sezione «La mia scheda»: calcola "
    "produzione e risparmio con i dati del tuo immobile."
)
"""Shown when the citizen asks for an estimate of their own house, which is not the assistant's."""

TOPICS = (
    "impianti fotovoltaici per la casa",
    "incentivi e detrazioni",
    "comunità energetiche rinnovabili (CER)",
    "autoconsumo e scambio dell'energia",
    "permessi e pratiche per l'installazione",
    "campagne di acquisto di gruppo del Comune",
    "uso dell'app BrightSide",
)
"""The topics the assistant answers on, everything else being sent to the offices."""

SUGGESTED_SECTIONS = ("I miei immobili", "La mia scheda", "Campagne", "Profilo")
"""The sections of the app an answer may point the citizen to, a closed list."""
