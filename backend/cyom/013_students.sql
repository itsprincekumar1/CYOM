CREATE TABLE student_profiles (
 student_id uuid PRIMARY KEY REFERENCES students ON DELETE CASCADE,
 details jsonb NOT NULL, guardian_approved_at timestamptz
);
CREATE TABLE student_collections (
 project_id uuid PRIMARY KEY REFERENCES projects ON DELETE CASCADE,
 pool bytea, question_count integer NOT NULL DEFAULT 0
);
CREATE TABLE papers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), project_id uuid NOT NULL REFERENCES student_collections ON DELETE CASCADE,
 snapshot bytea NOT NULL, minutes integer NOT NULL CHECK(minutes>0), marks numeric NOT NULL,
 question_count integer NOT NULL, created_at timestamptz DEFAULT now()
);
CREATE TABLE sittings (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), student_id uuid NOT NULL REFERENCES students ON DELETE CASCADE,
 paper_id uuid NOT NULL REFERENCES papers ON DELETE CASCADE, started timestamptz DEFAULT now(),
 deadline timestamptz NOT NULL, finished timestamptz, exits integer NOT NULL DEFAULT 0,
 state text NOT NULL DEFAULT 'writing' CHECK(state IN ('writing','upload','terminated','incomplete','submitted','graded')),
 sheet bytea, result jsonb
);
CREATE UNIQUE INDEX single_sitting ON sittings(student_id) WHERE state IN ('writing','upload');
