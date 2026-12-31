"""/api/documents: read uploaded papers and propose facts for a new case. Nothing is stored here: the
browser holds the text until the user creates the case (POST /api/cases). Both routes refuse (422) without the
client's consent (backend/core/consent.py)."""
from fastapi import APIRouter, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from backend import store
from backend.agents import document_reader
from backend.agents.fake import fake_chat
from backend.api import auth
from backend.api.schemas import DocumentRead, DocumentsIn, FoundFacts
from backend.core import consent
from backend.core.config import flag
from backend.core.privacy import hide_client
from backend.ingest.uploads import MAX_BYTES, CannotRead, read_file

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _need_consent(version: str | None) -> None:
    try:
        consent.check(version)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/read", response_model=DocumentRead, openapi_extra={"requestBody": {
    "required": True, "content": {kind: {"schema": {"type": "string", "format": "binary"}}
                                  for kind in ("application/pdf", "image/jpeg", "image/png", "image/webp")}}})
async def read(request: Request, consent_version: str | None = Query(None, max_length=20, description=(
        "The version of the consent sentence the advisor ticked (GET /api/consent)"))) -> dict:
    """The text of one PDF or photo (the request body), page by page. Scans are read on this server; no
    model is used and nothing is stored."""
    _need_consent(consent_version)
    data = bytearray()
    async for part in request.stream():
        data += part
        if len(data) > MAX_BYTES:
            raise HTTPException(413, f"This file is larger than {MAX_BYTES // 1024 // 1024} MB.")
    try:
        return await run_in_threadpool(read_file, bytes(data))
    except CannotRead as e:
        raise HTTPException(422, str(e)) from e


@router.post("/facts", response_model=FoundFacts)
def facts(body: DocumentsIn, advisor: auth.CurrentAdvisor) -> dict:
    """Facts found in the papers, each with its quote and page (one model call, with the client's name, phone
    and email hidden). Only proposals."""
    _need_consent(body.consent.version)
    client = store.require_client(advisor["id"], body.client_id)
    documents = body.model_dump(mode="json")["documents"]
    if document_reader.text_length(documents) > document_reader.MAX_TEXT:
        raise HTTPException(422, "These papers are too long to read in one go. Leave out the ones that matter least "
                                 "(a long itemised bill, for example).")
    try:
        with hide_client(client):
            return document_reader.read_documents(documents, **({"chat_fn": fake_chat} if flag("AGENTS_FAKE") else {}))
    except Exception as e:
        print(f"    document reader failed: {type(e).__name__}")
        raise HTTPException(503, "The papers could not be read just now. Try again in a minute, or type the facts "
                                 "into the form.") from e
