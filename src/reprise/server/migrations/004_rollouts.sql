-- False for a computer that only sends recordings, for example rebuilt drives.
ALTER TABLE robots ADD COLUMN takes_releases boolean NOT NULL DEFAULT true;

CREATE TABLE releases (
    name text PRIMARY KEY,
    settings text NOT NULL,
    created timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE rollouts (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    release text NOT NULL REFERENCES releases (name),
    -- Robots go back to this one. The first rollout has none.
    previous text REFERENCES releases (name),
    -- Share of the robots in each stage, in percent.
    stages integer[] NOT NULL,
    stage integer NOT NULL DEFAULT 0,
    -- All robots in the order in which they get the release. It stays the same for the whole rollout.
    robots text[] NOT NULL,
    state text NOT NULL DEFAULT 'running' CHECK (state IN ('running', 'done', 'rolled back')),
    reason text,
    created timestamptz NOT NULL DEFAULT now(),
    ended timestamptz
);

-- Two rollouts at the same time would mix their evidence.
CREATE UNIQUE INDEX rollouts_one_running ON rollouts (state) WHERE state = 'running';

CREATE TABLE drives (
    id uuid PRIMARY KEY,
    number bigint GENERATED ALWAYS AS IDENTITY,
    robot text NOT NULL REFERENCES robots (name),
    release text NOT NULL,
    result text NOT NULL,
    failed_step text,
    -- The rollout and its stage for which this drive counts.
    rollout integer REFERENCES rollouts (id),
    stage integer,
    created timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX drives_rollout ON drives (rollout, stage, number);
