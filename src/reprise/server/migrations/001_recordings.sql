CREATE TABLE robots (
    name text PRIMARY KEY,
    token_hash text NOT NULL UNIQUE,
    created timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE recordings (
    id uuid PRIMARY KEY,
    robot text NOT NULL REFERENCES robots (name),
    name text NOT NULL,
    release text NOT NULL,
    settings text NOT NULL,
    sha256 text NOT NULL,
    size bigint NOT NULL CHECK (size > 0),
    part_size bigint NOT NULL CHECK (part_size > 0),
    upload text NOT NULL,
    state text NOT NULL DEFAULT 'uploading' CHECK (state IN ('uploading', 'stored', 'refused')),
    refusal text,
    created timestamptz NOT NULL DEFAULT now(),
    checked timestamptz,
    result text,
    failed_step text,
    place double precision[],
    goal double precision[],
    seconds double precision,
    -- A robot that asks again after a network loss gets its old upload back.
    UNIQUE (robot, sha256),
    CHECK ((state = 'refused') = (refusal IS NOT NULL))
);

CREATE INDEX recordings_newest ON recordings (created DESC, id);
