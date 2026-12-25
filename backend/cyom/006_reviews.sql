CREATE TABLE question_reviews (
    document_id uuid NOT NULL,
    ordinal integer NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    ciphertext bytea NOT NULL,
    saved_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (document_id, ordinal, revision),
    FOREIGN KEY (document_id, ordinal)
        REFERENCES extracted_questions(document_id, ordinal) ON DELETE CASCADE
);
