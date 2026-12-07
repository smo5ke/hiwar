-- Foundation metadata only. Account and relay tables are deferred until reviewed.
CREATE TABLE hiwar_schema_metadata (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    schema_version integer NOT NULL CHECK (schema_version > 0),
    installed_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO hiwar_schema_metadata(singleton, schema_version) VALUES (true, 1);
