"""/api/clients: the people an advisor makes complaints for. An advisor sees their own; an admin sees all."""
from fastapi import APIRouter

from backend import store
from backend.api import auth, views
from backend.api.schemas import ClientDetail, ClientIn, ClientRow

router = APIRouter(prefix="/api/clients", tags=["clients"])


@router.get("", response_model=list[ClientRow])
def list_clients(advisor: auth.CurrentAdvisor) -> list[dict]:
    return [views.client(advisor["id"], c) for c in store.list_clients(advisor["id"])]


@router.post("", response_model=ClientRow, status_code=201)
def create_client(body: ClientIn, advisor: auth.CurrentAdvisor) -> dict:
    client_id = store.create_client(advisor["id"], body.name, body.phone, body.email)
    return views.client(advisor["id"], store.require_client(advisor["id"], client_id))


@router.get("/{client_id}", response_model=ClientDetail)
def get_client(client_id: str, advisor: auth.CurrentAdvisor) -> dict:
    """The client and their cases."""
    client = store.require_client(advisor["id"], client_id)
    cases = store.list_cases(advisor["id"], client_id)
    return {**views.client(advisor["id"], client), "cases": [views.summary(advisor["id"], c) for c in cases]}


@router.put("/{client_id}", response_model=ClientRow)
def update_client(client_id: str, body: ClientIn, advisor: auth.CurrentAdvisor) -> dict:
    """Replace the client's details: a phone or email left out is removed."""
    store.update_client(advisor["id"], client_id, body.name, body.phone, body.email)
    return views.client(advisor["id"], store.require_client(advisor["id"], client_id))
