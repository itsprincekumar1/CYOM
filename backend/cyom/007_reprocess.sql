ALTER TABLE documents
    ADD COLUMN reprocess_pages integer[],
    ADD COLUMN reprocess_failed boolean NOT NULL DEFAULT false,
    ADD COLUMN last_ordinal integer NOT NULL DEFAULT 0;
UPDATE documents d SET last_ordinal=COALESCE(
    (SELECT max(ordinal) FROM extracted_questions WHERE document_id=d.id), 0);

-- Share one immutable source snapshot across all reviewed questions from a page.
CREATE TABLE review_sources (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES documents ON DELETE CASCADE,
    page_number integer NOT NULL,
    ciphertext bytea NOT NULL,
    ocr_confidence integer
);
ALTER TABLE extracted_questions ADD COLUMN source_id uuid REFERENCES review_sources;
