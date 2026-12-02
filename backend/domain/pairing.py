from core.errors import DomainError

from domain import inventory, strikes


def open_pair(conn, set_id, body, actor):
    holder = inventory.holder(conn, set_id, lock=True)
    left,right = (strikes.get(conn, k) for k in (body.left_strike,body.right_strike))
    for hand, captured in (("left",left),("right",right)):
        if captured["label"] != "clear":
            raise DomainError(409, "Each side needs a completed strike classified clear")
        plate = inventory.plate(conn, captured["plate_id"])
        if plate["hand"] != hand or plate["lug_mm"] != holder["lug_mm"]:
            raise DomainError(409, "Plate hand or lug width does not fit the training frame")
    delta = abs(left["bass_ratio"]-right["bass_ratio"])
    if delta > holder["bass_limit"]:
        raise DomainError(409, "Left and right low-frequency ratios differ beyond the paired limit")
    if (left["plate_id"],right["plate_id"]) == (holder["left_plate"],holder["right_plate"]):
        raise DomainError(409, "A replacement trial must change at least one physical plate")
    return conn.execute(
        "INSERT INTO listening_pairs(set_id,operator_id,old_left,old_right,left_strike,right_strike,bass_delta) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (set_id,actor,holder["left_plate"],holder["right_plate"],left["id"],right["id"],delta),
    ).fetchone()
