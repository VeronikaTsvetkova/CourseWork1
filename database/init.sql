-- Сохранённые сети доступны из обоих интерфейсов
CREATE TABLE IF NOT EXISTS saved_networks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE CHECK (char_length(btrim(name)) BETWEEN 1 AND 100),
    source text NOT NULL CHECK (source ~ '^[A-Z]{1,12}$'),
    sink text NOT NULL CHECK (sink ~ '^[A-Z]{1,12}$' AND sink <> source),
    edges jsonb NOT NULL CHECK (jsonb_typeof(edges) = 'array' AND jsonb_array_length(edges) BETWEEN 1 AND 500),
    created_at timestamptz NOT NULL DEFAULT now()
);
