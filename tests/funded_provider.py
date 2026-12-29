"""Replace only the provider HTTP transport inside the disposable test stack."""

from collections.abc import Iterator
import json
import smtplib
import sys
from pathlib import Path
from time import sleep

import httpx
import uvicorn

from app import app as application
from app.modules.execution.repositories.http_provider import HTTPProvider


def chunks() -> Iterator[bytes]:
    yield b'data: {"choices":[{"delta":{"content":"First"}}],"usage":{"prompt_tokens":10,"completion_tokens":5}}\n\n'
    for _ in range(12):
        sleep(0.25)
        yield b'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":5}}\n\n'
    yield b'data: {"choices":[{"delta":{"content":" last"}}]}\n\ndata: [DONE]\n\n'


def respond(request: httpx.Request) -> httpx.Response:
    if request.method == "GET" and request.url.path == "/v1/models":
        return httpx.Response(200, json={"data": []})
    with Path("/tmp/provider-calls").open("a") as calls:
        calls.write("run\n")
    assert request.headers["Authorization"] == "Bearer smoke-only"
    assert json.loads(request.content)["messages"][-1]["content"] == "Hello Alice"
    return httpx.Response(200, content=chunks())


def fixture_provider() -> HTTPProvider:
    return HTTPProvider(httpx.MockTransport(respond))


application.HTTPProvider = fixture_provider
if sys.argv[1] == "web":
    uvicorn.run(application.create_app(), host="0.0.0.0", port=8000)
else:
    from app.worker import app

    # Inject one definite rejection before handing any message to the local sink.
    send_message = smtplib.SMTP.send_message

    def reject_once(client: smtplib.SMTP, *args, **kwargs) -> None:
        smtplib.SMTP.send_message = send_message
        raise smtplib.SMTPDataError(451, b"Temporary failure")

    smtplib.SMTP.send_message = reject_once
    app.worker_main(["worker", "--pool=solo", "-Q", "execution,maintenance,email"])
