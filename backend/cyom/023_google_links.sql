CREATE TABLE google_links (
    session_digest bytea PRIMARY KEY REFERENCES sessions(digest) ON DELETE CASCADE,
    state_digest bytea UNIQUE NOT NULL,
    expires_at timestamptz NOT NULL
);
