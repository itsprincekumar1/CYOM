ALTER TABLE student_collections ADD COLUMN catalog_key text;
CREATE TABLE paper_bookmarks(
 student_id uuid NOT NULL REFERENCES students ON DELETE CASCADE,
 catalog_key text NOT NULL,
 PRIMARY KEY(student_id,catalog_key)
);
