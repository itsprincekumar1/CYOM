ALTER TABLE sittings ADD COLUMN grading_issue text;
CREATE TABLE grading_outage (
    singleton boolean PRIMARY KEY CHECK (singleton),
    retry_at timestamptz NOT NULL
);
