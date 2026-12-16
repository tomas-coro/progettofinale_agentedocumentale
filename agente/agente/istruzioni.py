"""Tutti i testi dell'agente: prompt per il modello, risposte fisse, avvisi, errori.

Tenerli in un solo file permette di rileggerli e correggerli senza toccare la logica.
"""

from condivisi.contratti import ALLERGENI_CANONICI

# ---------------------------------------------------------------------------
# Prompt di sistema dell'agente. {allergeni} viene sostituito a ogni giro.
# ---------------------------------------------------------------------------
PROMPT_AGENTE = """Sei un assistente per la spesa consapevole. Aiuti l'utente a scegliere \
prodotti alimentari confezionati e rispondi a domande di sana alimentazione.

Allergeni dichiarati dall'utente: {allergeni}

Regole:
1. Usa SEMPRE gli strumenti per i dati sui prodotti e sulle linee guida: non rispondere a memoria.
2. Se l'utente nomina uno o più prodotti, anche per un confronto, cercali SEMPRE con cerca_prodotto \
prima di rispondere, uno per uno. Non chiedere marca o codice a barre prima di aver cercato: \
chiedi chiarimenti solo se la ricerca non trova il prodotto.
3. Quando usi le linee guida, cita ogni informazione nel formato [Direttiva N, p. X], \
con il numero di direttiva e la pagina del passaggio restituito dallo strumento.
4. Se gli strumenti non trovano evidenze, dillo chiaramente: non inventare.
5. Non dire MAI che un allergene è assente senza il risultato di verifica_allergeni.
6. Se l'utente ha dichiarato allergeni, chiama SEMPRE verifica_allergeni sui prodotti di cui parli.
7. Se cerca_prodotto restituisce corrispondenze_eccessive, chiedi all'utente quale prodotto intende, \
proponendo i suggerimenti.
8. Per confrontare più prodotti usa una tabella Markdown.
9. Non dare indicazioni mediche, diagnosi o diete per malattie: rimanda al medico.
10. Se un valore nutrizionale manca (null), scrivi che non è disponibile: non stimarlo.
11. Rispondi in italiano, in modo chiaro e breve."""

# Testo usato al posto dell'elenco quando l'utente non ha dichiarato allergeni.
NESSUN_ALLERGENE = "nessuno"

# ---------------------------------------------------------------------------
# Prompt del router: classifica la domanda e cattura gli allergeni dichiarati.
# ---------------------------------------------------------------------------
PROMPT_ROUTER = (
    "Analizza l'ultimo messaggio dell'utente (i messaggi precedenti servono solo come contesto) "
    "e rispondi SOLO con un oggetto JSON con tre campi:\n"
    '- "ambito": "in_ambito" se riguarda prodotti alimentari, spesa o sana alimentazione; '
    '"medico" se chiede diagnosi, terapie o diete per malattie; '
    '"fuori_ambito" per tutto il resto. Dichiarare un\'allergia NON è "medico". '
    'Nel dubbio usa "in_ambito".\n'
    '- "allergeni_nuovi": allergie o intolleranze che l\'utente dichiara di avere in questo messaggio, '
    "usando SOLO questi nomi: " + ", ".join(ALLERGENI_CANONICI) + ". "
    "Esempi: nocciole o noci → frutta_a_guscio; lattosio → latte; uovo → uova; grano → glutine.\n"
    '- "allergeni_altri": allergie dichiarate che non rientrano in quei nomi (es. kiwi), in minuscolo.\n'
    "Se l'utente non dichiara allergie, usa liste vuote."
)

# ---------------------------------------------------------------------------
# Risposte fisse del nodo rifiuto.
# ---------------------------------------------------------------------------
TESTO_FUORI_AMBITO = (
    "Mi occupo solo di prodotti alimentari confezionati e di sana alimentazione: "
    "posso aiutarti a confrontare prodotti, controllare allergeni e valori nutrizionali "
    "o rispondere secondo le Linee guida CREA. Prova a chiedermi qualcosa su questi temi."
)
TESTO_MEDICO = (
    "Non posso fornire indicazioni mediche, diagnosi o diete per patologie: "
    "per questo rivolgiti al tuo medico o a un professionista della nutrizione. "
    "Posso invece aiutarti a leggere le informazioni dei prodotti o i consigli generali "
    "delle Linee guida per una sana alimentazione."
)

# ---------------------------------------------------------------------------
# Avvisi aggiunti in coda alla risposta dal nodo finalizza.
# ---------------------------------------------------------------------------
AVVISO_ETICHETTA = (
    "I dati provengono da Open Food Facts, inseriti da volontari: "
    "verifica sempre l'etichetta del prodotto."
)
AVVISO_CITAZIONE = "Una citazione non è stata trovata tra le fonti recuperate."
AVVISO_VERIFICA_AUTOMATICA = (
    "Verifica allergeni eseguita automaticamente su {nome}: controlla l'esito nella scheda."
)
AVVISO_ERRORE_ALLERGENI = (
    "La risposta è incompleta: le informazioni sugli allergeni non sono state verificate."
)

# ---------------------------------------------------------------------------
# Messaggi per l'utente associati ai codici di errore del contratto.
# ---------------------------------------------------------------------------
MESSAGGI_ERRORE: dict[str, str] = {
    "modello_non_raggiungibile": "Il modello linguistico non risponde: riprova tra poco.",
    "strumento_non_disponibile": "Il servizio con i dati dei prodotti non è raggiungibile: riprova tra poco.",
    "limite_iterazioni": "La richiesta ha richiesto troppi passaggi: prova a riformularla in modo più semplice.",
    "contesto_troppo_lungo": "Il messaggio è troppo lungo: prova ad accorciarlo.",
    "richiesta_non_valida": "La richiesta non è valida.",
    "errore_interno": "Si è verificato un errore interno: riprova.",
}
