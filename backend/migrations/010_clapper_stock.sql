CREATE TABLE wood_plates (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    serial text NOT NULL UNIQUE,
    hand text NOT NULL CHECK(hand IN ('left','right')),
    lug_mm integer NOT NULL CHECK(lug_mm BETWEEN 5 AND 30)
);
CREATE TABLE clapper_sets (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text NOT NULL UNIQUE,
    left_plate bigint NOT NULL REFERENCES wood_plates(id),
    right_plate bigint NOT NULL REFERENCES wood_plates(id),
    lug_mm integer NOT NULL CHECK(lug_mm BETWEEN 5 AND 30),
    bass_limit double precision NOT NULL CHECK(bass_limit BETWEEN 0.01 AND .2),
    CHECK(left_plate<>right_plate)
);
