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
