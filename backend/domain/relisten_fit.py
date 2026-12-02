"""复听接线可能对调时的同一次拟合与归属判定。

规则：
- 一个分类器只拟合一次，同时给两路复听包络和两片试敲打分；
- 两路都判清晰，且每路在三类判分空间里有唯一最近的试敲、两片试敲手别不同，
  才按认出的左右走原复听验收；
- 任一条件不满足即归属不明，保留旧片。
"""
import math

from core.errors import DomainError

from domain import strike_svm

MIN_TRAINING = 30


def prepare(training, channel_rows, strike_rows):
    labels = {row["label"] for row in training}
    if len(labels) != 3 or len(training) < MIN_TRAINING:
        raise DomainError(409, "The recorded vocabulary needs all three strike categories")
    # 同一次拟合：复听两路与两片试敲共用该分类器。
    classifier = strike_svm.fit_classifier(training)
    channels = [
        {"channel": idx, "input": row,
         **dict(zip(("label", "scores", "margin"), scored))}
        for idx, (row, scored) in enumerate(
            zip(channel_rows, strike_svm.score_rows(classifier, channel_rows)), start=1
        )
    ]
    strikes = [
        {"strike": strike, "label": label, "scores": scores, "margin": margin}
        for strike, (label, scores, margin) in zip(
            strike_rows, strike_svm.score_rows(classifier, strike_rows)
        )
    ]
    return classifier, channels, strikes


def _distance(a, b):
    return math.sqrt(sum((a[name] - b[name]) ** 2 for name in strike_svm.LABELS))


def attribute(channels, strikes):
    """纯判定。成功返回 (True, "", outcome)，否则 (False, reason, None)。"""
    if len(channels) != 2 or len(strikes) != 2:
        return False, "Relisten needs two pickup channels and two trial strikes", None

    unclear = [str(c["channel"]) for c in channels if c["label"] != "clear"]
    if unclear:
        return False, "Relisten channel(s) not classified clear: " + ",".join(unclear), None

    hands = {s["strike"]["hand"] for s in strikes}
    if len(hands) != 2:
        return False, "The two trial strikes must come from different hands", None

    matches = []
    for channel in channels:
        ranked = sorted(
            (_distance(channel["scores"], s["scores"]), idx)
            for idx, s in enumerate(strikes)
        )
        nearest_distance, nearest_idx = ranked[0]
        if len(ranked) > 1 and ranked[1][0] <= nearest_distance:
            return (
                False,
                f"Channel {channel['channel']} has no unique nearest trial strike",
                None,
            )
        matches.append(
            {
                "channel": channel["channel"],
                "nearest_idx": nearest_idx,
                "nearest_distance": nearest_distance,
                "hand": strikes[nearest_idx]["strike"]["hand"],
            }
        )

    if matches[0]["nearest_idx"] == matches[1]["nearest_idx"]:
        return False, "Both pickup channels point to the same trial strike", None

    hand_to_channel = {m["hand"]: m["channel"] for m in matches}
    left_channel = hand_to_channel["left"]
    right_channel = hand_to_channel["right"]
    wiring = "straight" if (left_channel, right_channel) == (1, 2) else "swapped"
    outcome = {
        "matches": matches,
        "left_channel": left_channel,
        "right_channel": right_channel,
        "wiring": wiring,
    }
    return True, "", outcome
