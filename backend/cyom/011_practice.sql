CREATE TABLE exams (
 id uuid PRIMARY KEY, project_id uuid NOT NULL REFERENCES projects ON DELETE CASCADE,
 title text NOT NULL, minutes int NOT NULL, snapshot bytea NOT NULL, created_at timestamptz DEFAULT now()
);
CREATE TABLE attempts (
 id uuid PRIMARY KEY, exam_id uuid NOT NULL REFERENCES exams ON DELETE CASCADE,
 started_at timestamptz NOT NULL DEFAULT clock_timestamp(), deadline timestamptz NOT NULL,
 submitted_at timestamptz, answers bytea NOT NULL, revision integer NOT NULL DEFAULT 0,
 sheet bytea, result bytea
);
CREATE INDEX attempts_due ON attempts(deadline) WHERE submitted_at IS NULL;
CREATE TABLE score_changes (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, attempt_id uuid NOT NULL REFERENCES attempts ON DELETE CASCADE,
 details bytea NOT NULL, created_at timestamptz DEFAULT now()
);
