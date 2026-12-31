"""/api/advisors: who has an account, for admins. Accounts are made and changed with scripts/advisors.py."""
from fastapi import APIRouter

from backend import store
from backend.api import auth
from backend.api.schemas import AdvisorRow

router = APIRouter(prefix="/api/advisors", tags=["advisors"])


@router.get("", response_model=list[AdvisorRow], responses={403: {}})
def list_advisors(_admin: auth.CurrentAdmin) -> list[dict]:
    """Every account, disabled ones too. Admins only (403): advisors do not see each other."""
    return sorted(store.list_advisors(), key=lambda a: a["email"])
