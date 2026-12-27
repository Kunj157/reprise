-- A rebuilt drive points to the recording that it repeats.
ALTER TABLE recordings ADD COLUMN rebuild_of uuid REFERENCES recordings (id);

CREATE INDEX recordings_rebuild_of ON recordings (rebuild_of);
