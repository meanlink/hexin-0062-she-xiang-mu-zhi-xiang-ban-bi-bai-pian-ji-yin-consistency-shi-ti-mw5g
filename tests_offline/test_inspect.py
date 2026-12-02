"""离线验证 listening.inspect 的状态机与持久化分支（不依赖 Postgres）。

运行：PYTHONPATH=/workspace/backend python3 -I tests_offline/test_inspect.py
"""
import sys
import unittest

sys.path.insert(0, "/workspace/backend")
sys.path.insert(0, "/workspace/tests_offline")

from pydantic import ValidationError  # noqa: E402

from core.errors import DomainError  # noqa: E402
from domain import listening  # noqa: E402
from domain.contracts import RelistenChannel, RepeatInput  # noqa: E402

from test_relisten import (  # noqa: E402
    CLEAR, CLEAR_ALT, DAMPED, RATTLE, build_training, jitter,
)
from random import Random  # noqa: E402


class FakeCursor:
    def __init__(self, db):
        self.db = db

    def execute(self, sql, params=None):
        return self.db.execute(sql, params or ())

    def executemany(self, sql, seq):
        for params in seq:
            self.db.execute(sql, params)


class FakeTx:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConn:
    """最小化的内存连接：按 SQL 片段分发，支持 FOR UPDATE 加锁标记。"""

    def __init__(self, db):
        self.db = db

    def execute(self, sql, params=None):
        return self.db.execute(sql, params or ())

    def cursor(self):
        return FakeCursor(self.db)

    def transaction(self):
        return FakeTx(self.db)


class FakeDB:
    def __init__(self):
        self.tables = {
            "training_strikes": [], "wood_plates": [], "plate_strikes": [],
            "clapper_sets": [], "listening_pairs": [], "paired_listens": [],
            "relisten_channels": [],
        }
        self._id = {"paired_listens": 0, "relisten_channels": 0}
        self.locks = []

    def connect(self):
        return FakeConn(self)

    def execute(self, sql, params):
        s = " ".join(sql.split())
        if "FOR UPDATE" in s:
            self.locks.append(s[:60])
        if s.startswith("SELECT * FROM training_strikes"):
            return Result(self.tables["training_strikes"])
        if s.startswith("SELECT * FROM listening_pairs WHERE id=%s"):
            row = next((r for r in self.tables["listening_pairs"] if r["id"] == params[0]), None)
            return Result([row] if row else [])
        if s.startswith("SELECT * FROM clapper_sets WHERE id=%s"):
            row = next((r for r in self.tables["clapper_sets"] if r["id"] == params[0]), None)
            return Result([row] if row else [])
        if s.startswith("SELECT * FROM wood_plates WHERE id=%s"):
            row = next((r for r in self.tables["wood_plates"] if r["id"] == params[0]), None)
            return Result([row] if row else [])
        if s.startswith("SELECT * FROM plate_strikes WHERE id=%s"):
            row = next((r for r in self.tables["plate_strikes"] if r["id"] == params[0]), None)
            return Result([row] if row else [])
        if s.startswith("INSERT INTO paired_listens"):
            self._id["paired_listens"] += 1
            keys = (
                "pair_id inspector_id left_bass right_bass double_hit state failure_reason "
                "wiring_direction recognized_left_strike recognized_right_strike "
                "recognized_left_hand recognized_right_hand"
            ).split()
            row = {"id": self._id["paired_listens"], **dict(zip(keys, params))}
            self.tables["paired_listens"].append(row)
            return Result([row])
        if s.startswith("INSERT INTO relisten_channels"):
            self._id["relisten_channels"] += 1
            keys = (
                "listen_id channel bass_ratio envelope label score_clear score_rattle "
                "score_damped nearest_strike nearest_distance channel_order"
            ).split()
            row = {"id": self._id["relisten_channels"], **dict(zip(keys, params))}
            self.tables["relisten_channels"].append(row)
            return Result([row])
        if s.startswith("UPDATE clapper_sets SET left_plate"):
            holder = self.tables["clapper_sets"][0]
            holder["left_plate"], holder["right_plate"] = params[0], params[1]
            return Result([])
        if s.startswith("UPDATE listening_pairs SET state='installed'"):
            pair = next(r for r in self.tables["listening_pairs"] if r["id"] == params[0])
            pair["state"] = "installed"
            return Result([])
        if s.startswith("SELECT rc.* FROM relisten_channels"):
            rows = [c for c in self.tables["relisten_channels"]]
            return Result(rows)
        if s.startswith("SELECT * FROM paired_listens WHERE pair_id=%s"):
            return Result([r for r in self.tables["paired_listens"] if r["pair_id"] == params[0]])
        raise AssertionError("Unhandled SQL: " + s)


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


def channel(vec, bass):
    return RelistenChannel(bass_ratio=bass, envelope=vec)


def repeat(ch1, ch2, double_hit=False):
    return RepeatInput(channel_1=ch1, channel_2=ch2, double_hit=double_hit)


class InspectFlowTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeDB()
        self.rng = Random(11)
        self.db.tables["training_strikes"] = build_training()
        # 两片试敲：左片 CLEAR、右片 CLEAR_ALT，分属左右手。
        self.left_strike = {"id": 101, "plate_id": 11, "bass_ratio": .40,
                            "envelope": CLEAR, "label": "clear"}
        self.right_strike = {"id": 102, "plate_id": 22, "bass_ratio": .42,
                             "envelope": CLEAR_ALT, "label": "clear"}
        self.db.tables["plate_strikes"] = [dict(self.left_strike), dict(self.right_strike)]
        self.db.tables["wood_plates"] = [
            {"id": 11, "serial": "CAND-L", "hand": "left", "lug_mm": 12},
            {"id": 22, "serial": "CAND-R", "hand": "right", "lug_mm": 12},
        ]
        self.db.tables["clapper_sets"] = [{
            "id": 1, "code": "WOOD-CLASS-12", "left_plate": 1, "right_plate": 2,
            "lug_mm": 12, "bass_limit": .08,
        }]
        self.pair = {
            "id": 50, "set_id": 1, "operator_id": 7, "old_left": 1, "old_right": 2,
            "left_strike": 101, "right_strike": 102, "bass_delta": .02, "state": "listening",
        }
        self.db.tables["listening_pairs"] = [self.pair]
        # monkeypatch 事务上下文
        import core.db as dbmod
        self._orig = dbmod.transaction
        dbmod.transaction = lambda: FakeTx(self.db)
        listening.transaction = lambda: FakeTx(self.db)

    def tearDown(self):
        import core.db as dbmod
        dbmod.transaction = self._orig
        listening.transaction = self._orig

    def _conn(self):
        return self.db.connect()

    def test_swapped_relisten_passes_and_installs_recognized_plates(self):
        # 接线对调：通道1是右片声，通道2是左片声；低频按认出的左右比对仍在 .05 内。
        body = repeat(
            channel(jitter(CLEAR_ALT, self.rng), .42),
            channel(jitter(CLEAR, self.rng), .40),
        )
        record = listening.inspect(self._conn(), 50, body, inspector=99)
        self.assertEqual(record["state"], "matched")
        self.assertEqual(record["wiring_direction"], "swapped")
        self.assertEqual(record["recognized_left_strike"], 101)
        self.assertEqual(record["recognized_right_strike"], 102)
        self.assertEqual(self.pair["state"], "installed")
        holder = self.db.tables["clapper_sets"][0]
        self.assertEqual((holder["left_plate"], holder["right_plate"]), (11, 22))
        rows = self.db.tables["relisten_channels"]
        self.assertEqual([r["channel"] for r in rows], [1, 2])
        self.assertTrue(all(r["label"] == "clear" for r in rows))
        self.assertEqual({r["nearest_strike"] for r in rows}, {101, 102})

    def test_unclear_attribution_retains_original_and_keeps_pair_open(self):
        body = repeat(channel(DAMPED, .40), channel(jitter(CLEAR_ALT, self.rng), .42))
        record = listening.inspect(self._conn(), 50, body, inspector=99)
        self.assertEqual(record["state"], "retain_original")
        self.assertIsNone(record["wiring_direction"])
        self.assertEqual(self.pair["state"], "listening")  # 留旧片，不换
        holder = self.db.tables["clapper_sets"][0]
        self.assertEqual((holder["left_plate"], holder["right_plate"]), (1, 2))

    def test_gate_failure_after_attribution_retains_original(self):
        # 归属清楚，但低频比对超出 .05：走原验收失败，留旧。
        body = repeat(
            channel(jitter(CLEAR_ALT, self.rng), .55),
            channel(jitter(CLEAR, self.rng), .54),
        )
        record = listening.inspect(self._conn(), 50, body, inspector=99)
        self.assertEqual(record["state"], "retain_original")
        self.assertEqual(record["wiring_direction"], "swapped")  # 归属仍有记录
        self.assertEqual(self.pair["state"], "listening")

    def test_double_hit_retains_original(self):
        body = repeat(
            channel(jitter(CLEAR_ALT, self.rng), .42),
            channel(jitter(CLEAR, self.rng), .40),
            double_hit=True,
        )
        record = listening.inspect(self._conn(), 50, body, inspector=99)
        self.assertEqual(record["state"], "retain_original")
        self.assertEqual(self.pair["state"], "listening")

    def test_old_verdict_cannot_release_after_rerecord(self):
        # 第一次重录：双击留旧；第二次重录通过才换片。第一次的 matched 索引不可能放行。
        first = repeat(
            channel(jitter(CLEAR_ALT, self.rng), .42),
            channel(jitter(CLEAR, self.rng), .40),
            double_hit=True,
        )
        r1 = listening.inspect(self._conn(), 50, first, inspector=99)
        self.assertEqual(r1["state"], "retain_original")
        self.assertEqual(self.pair["state"], "listening")
        second = repeat(
            channel(jitter(CLEAR_ALT, self.rng), .42),
            channel(jitter(CLEAR, self.rng), .40),
        )
        r2 = listening.inspect(self._conn(), 50, second, inspector=99)
        self.assertEqual(r2["state"], "matched")
        self.assertEqual(self.pair["state"], "installed")
        # 第三次提交：单子已 installed，直接 409，不会重复换片。
        with self.assertRaises(DomainError) as ctx:
            listening.inspect(self._conn(), 50, second, inspector=99)
        self.assertEqual(ctx.exception.status, 409)
        self.assertEqual(len(self.db.tables["paired_listens"]), 2)

    def test_calculation_failure_persists_and_is_retryable_without_replacing(self):
        import domain.relisten_fit as rf
        orig_prepare = rf.prepare

        def boom(*_a, **_kw):
            raise RuntimeError("svm exploded")

        rf.prepare = boom
        try:
            body = repeat(
                channel(jitter(CLEAR_ALT, self.rng), .42),
                channel(jitter(CLEAR, self.rng), .40),
            )
            with self.assertRaises(DomainError) as ctx:
                listening.inspect(self._conn(), 50, body, inspector=99)
            self.assertEqual(ctx.exception.status, 502)
        finally:
            rf.prepare = orig_prepare
        failed = self.db.tables["paired_listens"][-1]
        self.assertEqual(failed["state"], "failed")
        self.assertEqual(self.pair["state"], "listening")  # 没换片
        self.assertEqual(len(self.db.tables["relisten_channels"]), 2)  # 原包络已留痕
        # 用原包络重试，计算恢复后正常通过。
        record = listening.inspect(self._conn(), 50, body, inspector=99)
        self.assertEqual(record["state"], "matched")
        self.assertEqual(self.pair["state"], "installed")

    def test_same_inspector_as_operator_rejected(self):
        body = repeat(channel(CLEAR_ALT, .42), channel(CLEAR, .40))
        with self.assertRaises(DomainError) as ctx:
            listening.inspect(self._conn(), 50, body, inspector=7)
        self.assertEqual(ctx.exception.status, 409)

    def test_contract_rejects_wrong_envelope_length(self):
        with self.assertRaises(ValidationError):
            RelistenChannel(bass_ratio=.4, envelope=RATTLE[:11])

    def test_detail_exposes_channels_scores_and_recognized_hands(self):
        from domain import pair_store

        body = repeat(
            channel(jitter(CLEAR_ALT, self.rng), .42),
            channel(jitter(CLEAR, self.rng), .40),
        )
        listening.inspect(self._conn(), 50, body, inspector=99)
        detail = pair_store.detail(self._conn(), 50)
        self.assertEqual(detail["state"], "installed")
        self.assertEqual(len(detail["repeat"]), 1)
        row = detail["repeat"][0]
        self.assertEqual(row["wiring_direction"], "swapped")
        self.assertEqual(row["recognized_left_hand"], "left")
        self.assertEqual(row["recognized_right_hand"], "right")
        channels = row["channels"]
        self.assertEqual([c["channel"] for c in channels], [1, 2])
        # 原通道包络、三类判分、认出的试敲都对得上。
        for c in channels:
            self.assertEqual(len(c["envelope"]), 12)
            self.assertIsNotNone(c["score_clear"])
            self.assertIsNotNone(c["score_rattle"])
            self.assertIsNotNone(c["score_damped"])
            self.assertEqual(c["label"], "clear")
        self.assertEqual({c["nearest_strike"] for c in channels}, {101, 102})


if __name__ == "__main__":
    unittest.main(verbosity=2)
