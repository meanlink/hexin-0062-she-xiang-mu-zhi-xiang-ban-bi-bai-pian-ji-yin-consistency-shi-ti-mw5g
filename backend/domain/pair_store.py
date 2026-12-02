from core.errors import DomainError


def get(conn, key, *, lock=False):
    row = conn.execute(
        "SELECT * FROM listening_pairs WHERE id=%s" + (" FOR UPDATE" if lock else ""), (key,)
    ).fetchone()
    if not row:
        raise DomainError(404, "Clapper listening pair not found")
    return row


def detail(conn, key):
    pair = get(conn, key)
    repeats = conn.execute(
        "SELECT * FROM paired_listens WHERE pair_id=%s ORDER BY id", (key,)
    ).fetchall()
    channels = conn.execute(
        "SELECT rc.* FROM relisten_channels rc "
        "JOIN paired_listens pl ON pl.id = rc.listen_id "
        "WHERE pl.pair_id=%s ORDER BY pl.id, rc.channel",
        (key,),
    ).fetchall()
    by_listen = {}
    for channel in channels:
        by_listen.setdefault(channel["listen_id"], []).append(channel)
    return {
        **pair,
        "repeat": [{**row, "channels": by_listen.get(row["id"], [])} for row in repeats],
    }
