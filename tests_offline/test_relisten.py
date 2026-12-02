"""离线验证复听接线对调的同次拟合与归属判定（不依赖 Postgres/Docker）。

运行：PYTHONPATH=/workspace/backend python3 -I tests_offline/test_relisten.py
"""
import copy
import sys
import unittest
from random import Random

sys.path.insert(0, "/workspace/backend")

from domain import relisten_fit, strike_svm  # noqa: E402

CLEAR = [.05, .4, .98, .73, .47, .28, .17, .11, .07, .04, .03, .02]
CLEAR_ALT = [.03, .25, .95, .85, .6, .38, .24, .15, .09, .06, .04, .03]
RATTLE = [.10, .61, .91, .74, .26, .7, .24, .58, .17, .39, .13, .23]
DAMPED = [.01, .15, .37, .21, .12, .07, .04, .02, .01, .01, .01, .01]


def build_training():
    rng = Random(62)
    rows = []
    for group, vec in (("clear", CLEAR), ("rattle", RATTLE), ("damped", DAMPED)):
        for i in range(24):
            rows.append({
                "code": f"REF-{group}-{i}",
                "bass_ratio": rng.uniform(.20, .65),
                "envelope": [min(1.0, max(0.0, k + rng.uniform(-.025, .025))) for k in vec],
                "label": group,
            })
    return rows


def make_strike(hand, envelope, bass=.4):
    return {"id": None, "plate_id": None, "bass_ratio": bass, "envelope": list(envelope),
            "hand": hand}


def make_channel(envelope, bass=.4):
    return {"bass_ratio": bass, "envelope": list(envelope)}


def jitter(vec, rng, scale=.01):
    return [min(1.0, max(0.0, k + rng.uniform(-scale, scale))) for k in vec]


class AttributionTests(unittest.TestCase):
    def setUp(self):
        self.training = build_training()
        self.rng = Random(7)

    def _prepare(self, channels, strikes):
        return relisten_fit.prepare(self.training, channels, strikes)

    def test_single_fit_scores_all_four_rows(self):
        left = make_strike("left", CLEAR)
        right = make_strike("right", jitter(CLEAR, self.rng))
        classifier, channels, scored = self._prepare(
            [make_channel(CLEAR), make_channel(RATTLE)], [left, right]
        )
        self.assertEqual(len(channels), 2)
        self.assertEqual(len(scored), 2)
        # 同一次拟合：同一分类器对复听与试敲给出同尺度判分。
        direct = strike_svm.score_rows(classifier, [make_channel(CLEAR)])[0][1]
        self.assertEqual(direct, channels[0]["scores"])

    def test_straight_wiring_recognizes_left_and_right(self):
        left = make_strike("left", CLEAR, bass=.40)
        right = make_strike("right", CLEAR_ALT, bass=.42)
        ch1 = make_channel(jitter(CLEAR, self.rng), bass=.40)   # 物理通道1 = 左
        ch2 = make_channel(jitter(CLEAR_ALT, self.rng), bass=.42)  # 通道2 = 右
        _, channels, strikes = self._prepare([ch1, ch2], [left, right])
        self.assertEqual([c["label"] for c in channels], ["clear", "clear"])
        ok, reason, outcome = relisten_fit.attribute(channels, strikes)
        self.assertTrue(ok, reason)
        self.assertEqual(outcome["wiring"], "straight")
        self.assertEqual(outcome["left_channel"], 1)
        self.assertEqual(outcome["right_channel"], 2)
        hands = {m["channel"]: m["hand"] for m in outcome["matches"]}
        self.assertEqual(hands, {1: "left", 2: "right"})

    def test_swapped_wiring_is_detected_and_remapped(self):
        left = make_strike("left", CLEAR, bass=.40)
        right = make_strike("right", CLEAR_ALT, bass=.43)
        # 接线对调：通道1收到右片声，通道2收到左片声。
        ch1 = make_channel(jitter(CLEAR_ALT, self.rng), bass=.43)
        ch2 = make_channel(jitter(CLEAR, self.rng), bass=.40)
        _, channels, strikes = self._prepare([ch1, ch2], [left, right])
        self.assertEqual([c["label"] for c in channels], ["clear", "clear"])
        ok, reason, outcome = relisten_fit.attribute(channels, strikes)
        self.assertTrue(ok, reason)
        self.assertEqual(outcome["wiring"], "swapped")
        self.assertEqual(outcome["left_channel"], 2)
        self.assertEqual(outcome["right_channel"], 1)
        hands = {m["channel"]: m["hand"] for m in outcome["matches"]}
        self.assertEqual(hands, {1: "right", 2: "left"})

    def test_unclear_channel_keeps_original(self):
        left = make_strike("left", CLEAR)
        right = make_strike("right", jitter(CLEAR, self.rng))
        ch1 = make_channel(DAMPED)  # 闷，判不清
        ch2 = make_channel(jitter(right["envelope"], self.rng))
        _, channels, strikes = self._prepare([ch1, ch2], [left, right])
        ok, reason, outcome = relisten_fit.attribute(channels, strikes)
        self.assertFalse(ok)
        self.assertIsNone(outcome)
        self.assertIn("not classified clear", reason)

    def test_rattle_channel_keeps_original(self):
        left = make_strike("left", CLEAR)
        right = make_strike("right", jitter(CLEAR, self.rng))
        ch1 = make_channel(RATTLE)  # 抖响
        ch2 = make_channel(jitter(right["envelope"], self.rng))
        _, channels, strikes = self._prepare([ch1, ch2], [left, right])
        ok, reason, _ = relisten_fit.attribute(channels, strikes)
        self.assertFalse(ok)
        self.assertIn("not classified clear", reason)

    def test_same_hand_trials_rejected(self):
        # 两片试敲同手别（数据异常）：归属不明。
        left_a = make_strike("left", CLEAR)
        left_b = make_strike("left", jitter(CLEAR, self.rng))
        ch1 = make_channel(jitter(CLEAR, self.rng))
        ch2 = make_channel(jitter(CLEAR, self.rng))
        _, channels, strikes = self._prepare([ch1, ch2], [left_a, left_b])
        ok, reason, _ = relisten_fit.attribute(channels, strikes)
        self.assertFalse(ok)
        self.assertIn("different hands", reason)

    def test_identical_scores_have_no_unique_nearest(self):
        # 两路复听判分完全相同 -> 对每路两个试敲等距，无唯一最近。
        left = make_strike("left", CLEAR, bass=.4)
        right = make_strike("right", CLEAR, bass=.4)
        shared = make_channel(CLEAR, bass=.4)
        _, channels, strikes = self._prepare(
            [copy.deepcopy(shared), copy.deepcopy(shared)], [left, right]
        )
        # 先确认两试敲判分确实一致，距离相等。
        self.assertEqual(strikes[0]["scores"], strikes[1]["scores"])
        ok, reason, _ = relisten_fit.attribute(channels, strikes)
        self.assertFalse(ok)
        self.assertIn("no unique nearest", reason)

    def test_missing_training_category_raises(self):
        partial = [r for r in self.training if r["label"] != "damped"]
        with self.assertRaises(Exception):
            relisten_fit.prepare(partial, [make_channel(CLEAR)], [make_strike("left", CLEAR)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
