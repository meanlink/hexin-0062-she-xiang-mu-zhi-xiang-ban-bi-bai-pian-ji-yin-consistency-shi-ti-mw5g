from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import listening, pair_store, pairing
from domain.contracts import RepeatInput, TrialInput

router = APIRouter(tags=["Replacement pairing and listening"])


@router.post("/clapper-sets/{key}/pairs",status_code=201)
def pair(key:int,body:TrialInput,user=Depends(allow("operator"))):
    with transaction() as conn:
        return pairing.open_pair(conn,key,body,user["id"])


@router.get("/listening-pairs/{key}")
def detail(key:int,_user=Depends(allow())):
    with transaction() as conn:
        return pair_store.detail(conn,key)


@router.post("/listening-pairs/{key}/relisten",status_code=201)
def verify(key:int,body:RepeatInput,user=Depends(allow("admin"))):
    with transaction() as conn:
        return listening.inspect(conn,key,body,user["id"])
