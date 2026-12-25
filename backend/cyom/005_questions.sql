ALTER TABLE document_pages ADD COLUMN ocr_confidence integer;
CREATE TABLE extracted_questions (
    document_id uuid NOT NULL,
    page_number integer NOT NULL,
    ordinal integer NOT NULL,
    ciphertext bytea NOT NULL,
    PRIMARY KEY (document_id, ordinal),
    FOREIGN KEY (document_id, page_number)
        REFERENCES document_pages(document_id, number) ON DELETE CASCADE
);
-- Reprocess existing clean documents. Never release quarantined or failed files.
UPDATE documents SET status='queued', attempts=0, due_at=now(), lease=NULL
WHERE status IN ('ready','needs_ocr');
