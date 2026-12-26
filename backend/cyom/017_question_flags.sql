CREATE TABLE question_flags (
 sitting_id uuid REFERENCES sittings ON DELETE CASCADE,
 position integer NOT NULL CHECK(position>=0),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(sitting_id,position)
);
