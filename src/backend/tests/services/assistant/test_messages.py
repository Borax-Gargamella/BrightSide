"""The fixed Italian texts of the assistant, pinned to the wording that was approved.

Nothing free-form reaches the citizen, so the wording agreed with the PMs is written out here a
second time, punctuation included, and a rewording of any of them breaks this test. The two closed
lists are checked here too, `La mia scheda` being the section an estimate is referred to.
"""

from services.assistant import messages

NOT_IN_KB = (
    "Non ho trovato una risposta nei contenuti ufficiali dell'Assistente. Puoi "
    "chiedere alla community di BrightSide. Intanto, qui trovi le domande frequenti."
)
"""The approved text, the one the PMs agreed word by word, punctuation included."""

APPROVED = {
    "AI_NOTICE": (
        "Le risposte sono generate da un'intelligenza artificiale a partire dai contenuti "
        "ufficiali di BrightSide. Controlla sempre le fonti indicate."
    ),
    "REFUSED_UNSAFE_QUESTION": (
        "Non posso rispondere a questa domanda: contiene richieste pericolose o "
        "linguaggio offensivo."
    ),
    "REFUSED_MEANINGLESS": "Non ho capito la domanda. Prova a riformularla con parole tue.",
    "REFUSED_UNSAFE_ANSWER": (
        "Non posso mostrare la risposta a questa domanda. Prova a chiedere in un altro modo."
    ),
    "OUT_OF_SCOPE": (
        "Posso aiutarti solo su fotovoltaico, incentivi, comunità energetiche e uso di "
        "BrightSide. Per altre richieste puoi rivolgerti agli uffici qui sotto."
    ),
    "NOT_IN_KB": NOT_IN_KB,
    "PERSONAL_ESTIMATE": (
        "Per una stima sulla tua casa usa la sezione «La mia scheda»: calcola "
        "produzione e risparmio con i dati del tuo immobile."
    ),
}
"""Every text of the module, under the name it has there, each exactly as it was approved."""

SUGGESTED_SECTIONS = ("I miei immobili", "La mia scheda", "Campagne", "Profilo")
"""The sections of the app an answer may point the citizen to, a closed list."""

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


def test_messages_are_italian_and_fixed():
    for name in sorted(APPROVED):
        assert getattr(messages, name) == APPROVED[name]

    assert messages.NOT_IN_KB == NOT_IN_KB
    assert messages.SUGGESTED_SECTIONS == SUGGESTED_SECTIONS
    assert messages.TOPICS == TOPICS
    assert "La mia scheda" in messages.SUGGESTED_SECTIONS

    for text in (*APPROVED.values(), *messages.TOPICS, *messages.SUGGESTED_SECTIONS):
        assert text
        assert text.strip() == text
