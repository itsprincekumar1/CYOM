ALTER TABLE sittings ADD COLUMN grading_attempts integer DEFAULT 0 NOT NULL,
ADD COLUMN retry_at timestamptz DEFAULT now() NOT NULL;
