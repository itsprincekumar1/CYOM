ALTER TABLE students ADD COLUMN verified boolean NOT NULL DEFAULT false;
CREATE TABLE email_actions (
 student_id uuid REFERENCES students ON DELETE CASCADE,
 purpose text NOT NULL,
 digest bytea UNIQUE NOT NULL,
 expires_at timestamptz NOT NULL,
 PRIMARY KEY(student_id,purpose)
);
CREATE TABLE audit_events (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 student_id uuid REFERENCES students ON DELETE CASCADE,
 action text NOT NULL, resource uuid, created_at timestamptz DEFAULT now()
);
