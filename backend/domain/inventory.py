from core.errors import DomainError


def plate(conn, key):
    row = conn.execute("SELECT * FROM wood_plates WHERE id=%s", (key,)).fetchone()
    if not row:
        raise DomainError(404, "Wooden clapper plate not found")
    return row


def holder(conn, key, *, lock=False):
    suffix = " FOR UPDATE" if lock else ""
    row = conn.execute("SELECT * FROM clapper_sets WHERE id=%s"+suffix, (key,)).fetchone()
    if not row:
        raise DomainError(404, "Training clapper set not found")
    return row
