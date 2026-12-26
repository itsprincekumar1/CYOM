ALTER TABLE question_flags ADD COLUMN verdict text CHECK(verdict IN ('clear','ambiguous','incomplete','unavailable')),
ADD COLUMN tries smallint NOT NULL DEFAULT 0,
ADD COLUMN next_review timestamptz NOT NULL DEFAULT now();
CREATE INDEX outstanding_flags ON question_flags(next_review) WHERE verdict IS NULL;
