CREATE TABLE student_identities(
 issuer text NOT NULL, subject text NOT NULL,
 student_id uuid UNIQUE NOT NULL REFERENCES students ON DELETE CASCADE,
 recent_session bytea REFERENCES sessions(digest) ON DELETE SET NULL,
 recent_until timestamptz,
 PRIMARY KEY(issuer,subject)
);
