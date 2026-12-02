from core.errors import DomainError
from core.jobs import enqueue

from domain import inventory, strike_svm

TASK = "classify_clapper_strike"


def get(conn, key):
    row = conn.execute("SELECT * FROM plate_strikes WHERE id=%s", (key,)).fetchone()
    if not row:
        raise DomainError(404, "Strike capture not found")
    return row


def store(conn, plate_id, body):
    inventory.plate(conn, plate_id)
    if max(body.envelope) < .05:
        raise DomainError(422, "The pickup envelope has no usable impact")
    job = enqueue(conn, TASK, {})
    created = conn.execute(
        "INSERT INTO plate_strikes(plate_id,job_id,bass_ratio,envelope) VALUES (%s,%s,%s,%s) RETURNING *",
        (plate_id, job["id"], body.bass_ratio, body.envelope),
    ).fetchone()
    conn.execute("UPDATE jobs SET payload=jsonb_build_object('strike_id',%s::bigint) WHERE id=%s",
                 (created["id"], job["id"]))
    return created


def execute(conn, key):
    strike = get(conn, key)
    training = conn.execute("SELECT * FROM training_strikes ORDER BY id").fetchall()
    if len({x["label"] for x in training}) != 3 or len(training) < 30:
        raise DomainError(409, "The recorded vocabulary needs all three strike categories")
    label, margin, peak, late = strike_svm.predict(training, strike)
    return conn.execute(
        "UPDATE plate_strikes SET label=%s,margin=%s,envelope_peak=%s,late_energy=%s,training_count=%s "
        "WHERE id=%s RETURNING *",
        (label,margin,peak,late,len(training),key),
    ).fetchone()
