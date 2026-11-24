CREATE TABLE IF NOT EXISTS conversazioni (
    id uuid PRIMARY KEY,
    titolo text NOT NULL DEFAULT '',
    riassunto text,
    allergeni_utente jsonb NOT NULL DEFAULT '[]',
    creata_il timestamptz NOT NULL DEFAULT now(),
    aggiornata_il timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE conversazioni ADD COLUMN IF NOT EXISTS allergeni_utente jsonb NOT NULL DEFAULT '[]';

CREATE TABLE IF NOT EXISTS messaggi (
    id uuid PRIMARY KEY,
    conversazione_id uuid NOT NULL REFERENCES conversazioni(id) ON DELETE CASCADE,
    ruolo text NOT NULL CHECK (ruolo IN ('utente', 'assistente')),
    contenuto text NOT NULL,
    fonti jsonb NOT NULL DEFAULT '[]',
    strumenti jsonb NOT NULL DEFAULT '[]',
    schede_prodotto jsonb NOT NULL DEFAULT '[]',
    errore boolean NOT NULL DEFAULT false,
    creato_il timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS messaggi_conversazione_idx ON messaggi (conversazione_id, creato_il);
