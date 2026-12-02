CREATE TABLE listening_pairs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    set_id bigint NOT NULL REFERENCES clapper_sets(id),
    operator_id bigint NOT NULL REFERENCES users(id),
    old_left bigint NOT NULL REFERENCES wood_plates(id),
    old_right bigint NOT NULL REFERENCES wood_plates(id),
    left_strike bigint NOT NULL REFERENCES plate_strikes(id),
    right_strike bigint NOT NULL REFERENCES plate_strikes(id),
    bass_delta double precision NOT NULL CHECK(bass_delta >= 0),
    state text NOT NULL DEFAULT 'listening' CHECK(state IN ('listening','installed'))
);
CREATE UNIQUE INDEX active_listen_pair ON listening_pairs(set_id) WHERE state='listening';
