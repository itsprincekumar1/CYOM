-- Each document is its own durable job, including pre-existing uploads.
ALTER TABLE documents
    ADD COLUMN status text NOT NULL DEFAULT 'queued' CHECK (status IN
        ('queued','scanning','extracting','ready','needs_ocr','quarantined','failed')),
    ADD COLUMN scanned_at timestamptz,
    ADD COLUMN attempts integer NOT NULL DEFAULT 0,
    ADD COLUMN due_at timestamptz DEFAULT now(),
    ADD COLUMN lease uuid;
CREATE INDEX pending_documents ON documents(due_at) WHERE due_at IS NOT NULL;
CREATE TABLE document_pages (
    document_id uuid REFERENCES documents ON DELETE CASCADE,
    number integer CHECK (number > 0),
    ciphertext bytea NOT NULL,
    PRIMARY KEY(document_id, number)
);
