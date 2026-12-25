CREATE TABLE extraction_runs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 document_id uuid NOT NULL REFERENCES documents ON DELETE CASCADE,
 created_at timestamptz DEFAULT now(),
 selected integer[],
 settings jsonb NOT NULL,
 payload bytea NOT NULL
);
CREATE INDEX run_history ON extraction_runs(document_id,created_at DESC);
