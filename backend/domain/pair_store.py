from core.errors import DomainError


def get(conn, key, *, lock=False):
    row = conn.execute("SELECT * FROM listening_pairs WHERE id=%s"+(" FOR UPDATE" if lock else ""), (key,)).fetchone()
    if not row:
        raise DomainError(404, "Clapper listening pair not found")
    return row


def detail(conn, key):
    return {**get(conn,key), "repeat": conn.execute(
        "SELECT * FROM paired_listens WHERE pair_id=%s ORDER BY id", (key,),
    ).fetchall()}
