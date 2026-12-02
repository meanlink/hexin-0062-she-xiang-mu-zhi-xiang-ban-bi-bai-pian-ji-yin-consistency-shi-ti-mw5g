from core.errors import DomainError

from domain import inventory, pair_store, relisten_fit, strikes

TOLERANCE = .05


def inspect(conn, key, body, inspector):
    pair = pair_store.get(conn, key, lock=True)
    if pair["state"] != "listening":
        raise DomainError(409, "The listening pair is no longer open")
    holder = inventory.holder(conn, pair["set_id"], lock=True)
    if inspector == pair["operator_id"]:
        raise DomainError(409, "A separate listener must review an open replacement pair")

    trial_left, trial_right = (strikes.get(conn, k) for k in
                               (pair["left_strike"], pair["right_strike"]))
    for trial in (trial_left, trial_right):
        if trial["label"] != "clear":
            raise DomainError(409, "Each side needs a completed strike classified clear")

    channel_inputs = [body.channel_1, body.channel_2]
    for index, channel in enumerate(channel_inputs, start=1):
        if max(channel.envelope) < .05:
            raise DomainError(422, f"Pickup channel {index} has no usable impact")

    training = conn.execute("SELECT * FROM training_strikes ORDER BY id").fetchall()
    channel_rows = [
        {"bass_ratio": c.bass_ratio, "envelope": c.envelope} for c in channel_inputs
    ]
    trial_rows = [
        {**trial_left, "hand": inventory.plate(conn, trial_left["plate_id"])["hand"]},
        {**trial_right, "hand": inventory.plate(conn, trial_right["plate_id"])["hand"]},
    ]

    try:
        _classifier, channels, scored_trials = relisten_fit.prepare(
            training, channel_rows, trial_rows
        )
        ok, reason, outcome = relisten_fit.attribute(channels, scored_trials)
    except DomainError:
        raise
    except Exception as exc:  # 计算失败：留痕后可用原包络重试，不换片。
        record = _persist(conn, pair, inspector, body, channels=None,
                          outcome=None, state="failed", reason="Calculation failed: " + str(exc))
        raise DomainError(502, "Relisten calculation failed; retry with the original envelopes") from exc

    if not ok:
        record = _persist(conn, pair, inspector, body, channels=channels,
                          outcome=None, state="retain_original", reason=reason)
        return record

    # 认出左右后走原复听验收：按认出的手别把物理通道映射回左右。
    left_input = channel_inputs[outcome["left_channel"] - 1]
    right_input = channel_inputs[outcome["right_channel"] - 1]
    same_tone = (
        max(abs(left_input.bass_ratio - trial_left["bass_ratio"]),
            abs(right_input.bass_ratio - trial_right["bass_ratio"])) <= TOLERANCE
    )
    matched = (
        same_tone
        and not body.double_hit
        and abs(left_input.bass_ratio - right_input.bass_ratio) <= holder["bass_limit"]
    )
    state = "matched" if matched else "retain_original"
    record = _persist(
        conn, pair, inspector, body, channels=channels, outcome=outcome,
        state=state,
        reason=None if matched else "Original relisten acceptance gate failed",
    )
    if matched:
        conn.execute(
            "UPDATE clapper_sets SET left_plate=%s,right_plate=%s WHERE id=%s",
            (trial_left["plate_id"], trial_right["plate_id"], holder["id"]),
        )
        conn.execute("UPDATE listening_pairs SET state='installed' WHERE id=%s", (key,))
    return record


def _persist(conn, pair, inspector, body, *, channels, outcome, state, reason):
    record = conn.execute(
        "INSERT INTO paired_listens(pair_id,inspector_id,left_bass,right_bass,double_hit,"
        "state,failure_reason,wiring_direction,recognized_left_strike,recognized_right_strike,"
        "recognized_left_hand,recognized_right_hand) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (
            pair["id"], inspector,
            body.channel_1.bass_ratio, body.channel_2.bass_ratio, body.double_hit,
            state, reason,
            outcome["wiring"] if outcome else None,
            pair["left_strike"] if outcome else None,
            pair["right_strike"] if outcome else None,
            "left" if outcome else None,
            "right" if outcome else None,
        ),
    ).fetchone()

    if channels is not None:
        for channel in channels:
            nearest = next(
                (m for m in (outcome or {}).get("matches", [])
                 if m["channel"] == channel["channel"]),
                None,
            )
            conn.execute(
                "INSERT INTO relisten_channels(listen_id,channel,bass_ratio,envelope,label,"
                "score_clear,score_rattle,score_damped,nearest_strike,nearest_distance,"
                "channel_order) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    record["id"], channel["channel"],
                    channel["input"]["bass_ratio"], channel["input"]["envelope"],
                    channel["label"],
                    channel["scores"]["clear"], channel["scores"]["rattle"],
                    channel["scores"]["damped"],
                    _trial_strike_id(pair, nearest) if nearest else None,
                    nearest["nearest_distance"] if nearest else 0.0,
                    channel["channel"],
                ),
            )
    else:
        # 计算失败时仍保留原通道包络，便于用同一批数据重试。
        for index, channel_input in enumerate((body.channel_1, body.channel_2), start=1):
            conn.execute(
                "INSERT INTO relisten_channels(listen_id,channel,bass_ratio,envelope,"
                "nearest_distance,channel_order) VALUES (%s,%s,%s,%s,%s,%s)",
                (record["id"], index, channel_input.bass_ratio, channel_input.envelope, 0.0, index),
            )
    return record


def _trial_strike_id(pair, match):
    return pair["left_strike"] if match["nearest_idx"] == 0 else pair["right_strike"]
