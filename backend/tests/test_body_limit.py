import asyncio

import pytest

from yolab_workorder.body_limit import BodyLimit, configured_limit


def test_configuration(monkeypatch):
    monkeypatch.delenv("API_MAX_BODY_BYTES", raising=False)
    assert configured_limit() == 65536
    monkeypatch.setenv("API_MAX_BODY_BYTES", "512")
    assert configured_limit() == 512
    monkeypatch.setenv("API_MAX_BODY_BYTES", "0")
    with pytest.raises(ValueError):
        configured_limit()


@pytest.mark.parametrize(
    "length,chunks,status",
    [
        (b"5", [], 413),
        (b"2", [b"1234", b"5"], 413),
        (b"bad", [], 400),
        (None, [b"12", b"34"], 200),
        (None, [None], None),
    ],
)
def test_stream_guard(length, chunks, status):
    messages = []
    remaining = iter(chunks)

    async def receive():
        chunk = next(remaining)
        if chunk is None:
            return {"type": "http.disconnect"}
        return {"type": "http.request", "body": chunk, "more_body": chunk != chunks[-1]}

    async def send(msg):
        messages.append(msg)

    async def downstream(scope, receive, send):
        assert (await receive())["body"] == b"1234"
        await send({"type": "http.response.start", "status": 200})

    scope = {
        "type": "http",
        "path": "/api/v1/login",
        "headers": [] if length is None else [(b"content-length", length)],
    }
    asyncio.run(BodyLimit(downstream, "/api/v1", 4)(scope, receive, send))
    assert [m["status"] for m in messages if "status" in m] == (
        [] if status is None else [status]
    )
