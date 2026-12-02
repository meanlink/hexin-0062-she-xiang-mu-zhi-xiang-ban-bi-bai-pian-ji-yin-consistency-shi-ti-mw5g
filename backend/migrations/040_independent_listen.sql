CREATE TABLE paired_listens (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pair_id bigint NOT NULL REFERENCES listening_pairs(id),
    inspector_id bigint NOT NULL REFERENCES users(id),
    left_bass double precision NOT NULL CHECK(left_bass BETWEEN 0 AND 1),
    right_bass double precision NOT NULL CHECK(right_bass BETWEEN 0 AND 1),
    double_hit boolean NOT NULL,
    state text NOT NULL CHECK(state IN ('retain_original','matched'))
);
CREATE UNIQUE INDEX one_matched_plate_listen ON paired_listens(pair_id) WHERE state='matched';
