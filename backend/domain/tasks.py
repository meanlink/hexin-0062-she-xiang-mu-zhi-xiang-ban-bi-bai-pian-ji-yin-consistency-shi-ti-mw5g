from core.errors import DomainError

from domain import strikes


def run(conn,kind,payload):
    if kind != strikes.TASK:
        raise DomainError(422,"Unknown wood clapper strike")
    return strikes.execute(conn,payload["strike_id"])
