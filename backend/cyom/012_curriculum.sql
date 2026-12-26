ALTER TABLE projects
 ADD COLUMN board text NOT NULL DEFAULT '',
 ADD COLUMN state_board text NOT NULL DEFAULT '',
 ADD COLUMN grade smallint CHECK (grade BETWEEN 6 AND 12),
 ADD COLUMN subject text NOT NULL DEFAULT '';
