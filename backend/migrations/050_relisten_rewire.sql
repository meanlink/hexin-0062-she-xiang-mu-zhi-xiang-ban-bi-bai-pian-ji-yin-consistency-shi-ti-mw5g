-- 复听台两路拾音线可能接反：复听按物理通道登记包络，同一次拟合给两路
-- 复听包络与两片试敲打分，归属不明时保留旧片。
ALTER TABLE paired_listens DROP CONSTRAINT IF EXISTS paired_listens_state_check;
ALTER TABLE paired_listens ADD CONSTRAINT paired_listens_state_check
    CHECK (state IN ('retain_original','matched','failed'));
ALTER TABLE paired_listens ADD COLUMN failure_reason text;
ALTER TABLE paired_listens ADD COLUMN recognized_left_strike bigint REFERENCES plate_strikes(id);
ALTER TABLE paired_listens ADD COLUMN recognized_right_strike bigint REFERENCES plate_strikes(id);
ALTER TABLE paired_listens ADD COLUMN recognized_left_hand text CHECK (recognized_left_hand IN ('left','right'));
ALTER TABLE paired_listens ADD COLUMN recognized_right_hand text CHECK (recognized_right_hand IN ('left','right'));
ALTER TABLE paired_listens ADD COLUMN wiring_direction text CHECK (wiring_direction IN ('straight','swapped'));

CREATE TABLE relisten_channels (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    listen_id bigint NOT NULL REFERENCES paired_listens(id) ON DELETE CASCADE,
    channel integer NOT NULL CHECK (channel IN (1,2)),
    bass_ratio double precision NOT NULL CHECK (bass_ratio BETWEEN 0 AND 1),
    envelope double precision[] NOT NULL CHECK (cardinality(envelope)=12),
    label text CHECK (label IN ('clear','rattle','damped')),
    score_clear double precision,
    score_rattle double precision,
    score_damped double precision,
    nearest_strike bigint REFERENCES plate_strikes(id),
    nearest_distance double precision NOT NULL DEFAULT 0,
    channel_order integer NOT NULL DEFAULT 0,
    UNIQUE (listen_id, channel)
);
