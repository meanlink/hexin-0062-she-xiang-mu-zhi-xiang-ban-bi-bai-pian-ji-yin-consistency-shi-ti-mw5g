from core.errors import DomainError

from domain import inventory, pair_store, strikes


def inspect(conn, key, body, inspector):
    starting = pair_store.get(conn, key)
    holder = inventory.holder(conn, starting["set_id"], lock=True)
    pair = pair_store.get(conn, key, lock=True)
    if pair["state"] != "listening" or inspector == pair["operator_id"]:
        raise DomainError(409, "A separate listener must review an open replacement pair")
    left,right = (strikes.get(conn,k) for k in (pair["left_strike"],pair["right_strike"]))
    same_tone = max(abs(body.left_bass-left["bass_ratio"]),abs(body.right_bass-right["bass_ratio"])) <= .05
    matched = same_tone and not body.double_hit and abs(body.left_bass-body.right_bass) <= holder["bass_limit"]
    record = conn.execute(
        "INSERT INTO paired_listens(pair_id,inspector_id,left_bass,right_bass,double_hit,state) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
        (key,inspector,body.left_bass,body.right_bass,body.double_hit,"matched" if matched else "retain_original"),
    ).fetchone()
    if matched:
        conn.execute("UPDATE clapper_sets SET left_plate=%s,right_plate=%s WHERE id=%s",
                     (left["plate_id"],right["plate_id"],holder["id"]))
        conn.execute("UPDATE listening_pairs SET state='installed' WHERE id=%s",(key,))
    return record
