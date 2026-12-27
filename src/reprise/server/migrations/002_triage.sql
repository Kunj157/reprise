CREATE TABLE groups (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind text NOT NULL,
    failed_step text,
    map text NOT NULL,
    -- The place of the first failure. Later ones join if they are near.
    x double precision,
    y double precision,
    created timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE recordings
    ADD COLUMN kind text,
    ADD COLUMN reason text,
    ADD COLUMN map text,
    ADD COLUMN spot double precision[],
    ADD COLUMN group_id integer REFERENCES groups (id);

CREATE INDEX recordings_group ON recordings (group_id);
