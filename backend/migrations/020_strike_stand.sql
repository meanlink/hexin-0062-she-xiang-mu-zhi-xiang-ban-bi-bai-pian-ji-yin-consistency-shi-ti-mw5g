CREATE TABLE training_strikes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text NOT NULL UNIQUE,
    bass_ratio double precision NOT NULL CHECK(bass_ratio BETWEEN 0 AND 1),
    envelope double precision[] NOT NULL CHECK(cardinality(envelope)=12),
    label text NOT NULL CHECK(label IN ('clear','rattle','damped'))
);
CREATE TABLE plate_strikes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    plate_id bigint NOT NULL REFERENCES wood_plates(id),
    job_id bigint NOT NULL UNIQUE REFERENCES jobs(id),
    bass_ratio double precision NOT NULL CHECK(bass_ratio BETWEEN 0 AND 1),
    envelope double precision[] NOT NULL CHECK(cardinality(envelope)=12),
    label text CHECK(label IN ('clear','rattle','damped')),
    margin double precision,
    envelope_peak double precision,
    late_energy double precision,
    training_count integer
);
