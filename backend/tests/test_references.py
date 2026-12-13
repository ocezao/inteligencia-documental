import asyncio
import json
import uuid
from unittest.mock import AsyncMock

import pytest

from app.models.schemas import ChatMessage, ChatRequest, ChunkOut
from app.routers import chat


@pytest.mark.parametrize("answer,count,status,valid,invalid", [
    ("Ver [2] e [1], inclusive [2].", 2, "matched", [1, 2], []),
    ("[0] e [9] com [1]", 1, "invalid", [1], [0, 9]),
    ("Ver [1, 2,2] e [3].", 3, "matched", [1, 2, 3], []),
    ("[2, 8] e [1]", 2, "invalid", [1, 2], [8]),
    ("[1, texto] e [2-5]", 5, "missing", [], []),
    ("Sem referência.", 2, "missing", [], []),
    ("Sem base.", 0, "no_sources", [], []),
    ("[1]", 0, "invalid", [], [1]),
])
def test_reference_audit(answer, count, status, valid, invalid):
    assert chat.audit_references(answer, count) == {
        "status": status, "valid": valid, "invalid": invalid
    }


def test_split_markers_in_stream(monkeypatch):
    session = {"id": uuid.uuid4(), "embedding_model": "local", "title": "Exemplo"}
    monkeypatch.setattr(chat, "_get_or_create_session", AsyncMock(return_value=session))
    monkeypatch.setattr(chat, "_save_message", AsyncMock())
    monkeypatch.setattr(chat, "_message_count", AsyncMock(return_value=4))
    chunk = ChunkOut(id=42, content="O prazo é de dez dias.", page_range=[3])
    monkeypatch.setattr(chat, "retrieve", AsyncMock(return_value=[chunk]))

    async def stream(prompt, messages, config):
        assert "português brasileiro" in prompt and "[1]" in prompt
        yield "Dez dias ["
        yield "1] e [8]."

    monkeypatch.setattr(chat, "generate_stream", stream)

    async def collect():
        request = ChatRequest(messages=[ChatMessage(role="user", content="Qual o prazo?")])
        return [json.loads(line[6:]) async for line in chat._chat_pipeline(request)]

    events = asyncio.run(collect())
    assert events[-2] == {"type": "references", "status": "invalid", "valid": [1], "invalid": [8]}
    assert events[-1]["full_response"] == "Dez dias [1] e [8]."


def test_http_stream_checks_group_against_this_turn(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()
    app.include_router(chat.router, prefix="/api")
    session = {"id": uuid.uuid4(), "embedding_model": "local", "title": "Prazos"}
    monkeypatch.setattr(chat, "_get_or_create_session", AsyncMock(return_value=session))
    monkeypatch.setattr(chat, "_save_message", AsyncMock())
    monkeypatch.setattr(chat, "_message_count", AsyncMock(return_value=4))
    chunks = [ChunkOut(id=73, content="O prazo é de 10 dias.", page_range=[2])]
    monkeypatch.setattr(chat, "retrieve", AsyncMock(return_value=chunks))

    async def stream(prompt, messages, config):
        yield "Dez dias [1,"
        yield " 8]."

    monkeypatch.setattr(chat, "generate_stream", stream)
    history = [
        {"role": "user", "content": "Qual era o prazo anterior?"},
        {"role": "assistant", "content": "Sete dias [8]."},
        {"role": "user", "content": "E agora?"},
    ]
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"messages": history})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [json.loads(line[6:]) for line in response.iter_lines() if line.startswith("data: ")]
    assert [e["type"] for e in events] == ["session", "sources", "token", "token", "references", "done"]
    assert events[1]["chunks"][0]["id"] == 73
    assert events[-2] == {"type": "references", "status": "invalid", "valid": [1], "invalid": [8]}
    assert events[-1]["full_response"] == "Dez dias [1, 8]."
