CREATE TABLE sitting_events (
 sitting_id uuid REFERENCES sittings ON DELETE CASCADE,
 token uuid NOT NULL,
 action text NOT NULL,
 PRIMARY KEY(sitting_id,token)
);
