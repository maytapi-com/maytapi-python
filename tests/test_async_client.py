import asyncio
import json

import httpx
import pytest

from maytapi import AsyncMaytapi, AuthenticationError, MaytapiConnectionError, MaytapiError

BASE = "https://api.maytapi.com/api/prod-1"
TOKEN = "b267697c-1111-2222-3333-2435e812efc1"


def make_client(handler):
    return AsyncMaytapi(
        product_id="prod-1",
        token=TOKEN,
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )


def run(coro):
    return asyncio.run(coro)


def test_send_text_request_shape():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["key"] = request.headers["x-maytapi-key"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"success": True, "data": {"msgId": "m1"}})

    async def main():
        async with make_client(handler) as c:
            return await c.send_text(111, "+90 530 123 45 67", "Hi", reply_to="abc")

    assert run(main())["data"]["msgId"] == "m1"
    assert seen["url"] == f"{BASE}/111/sendMessage"
    assert seen["key"] == TOKEN
    assert seen["body"] == {"to_number": "905301234567", "type": "text", "message": "Hi", "reply_to": "abc"}


def test_all_methods_hit_expected_paths():
    calls = []

    def handler(request: httpx.Request):
        calls.append((request.method, request.url.path, json.loads(request.content) if request.content else None))
        if request.url.path.endswith("/screen"):
            return httpx.Response(200, content=b"PNG", headers={"Content-Type": "image/png"})
        return httpx.Response(200, json={"success": True})

    async def main():
        c = make_client(handler)
        await c.list_phones()
        await c.status(111)
        assert await c.screen(111) == b"PNG"
        await c.queue(111)
        await c.send_media(111, "905301234567", "https://x.io/a.png", caption="c", filename="a.png")
        await c.check_phones(111, ["905301234567"])
        await c.get_groups(111)
        await c.send_group(111, "123", "hi")
        await c.set_webhook("https://example.com/h")
        await c.aclose()

    run(main())
    assert [(m, p) for m, p, _ in calls] == [
        ("GET", "/api/prod-1/listPhones"),
        ("GET", "/api/prod-1/111/status"),
        ("GET", "/api/prod-1/111/screen"),
        ("GET", "/api/prod-1/111/queue"),
        ("POST", "/api/prod-1/111/sendMessage"),
        ("POST", "/api/prod-1/111/checkPhones"),
        ("GET", "/api/prod-1/111/getGroups"),
        ("POST", "/api/prod-1/111/sendMessage"),
        ("POST", "/api/prod-1/setWebhook"),
    ]
    assert calls[4][2] == {
        "to_number": "905301234567", "type": "media", "message": "https://x.io/a.png",
        "text": "c", "filename": "a.png",
    }
    assert calls[5][2] == {"numbers": ["905301234567"]}
    assert calls[7][2]["to_number"] == "123@g.us"


def test_auth_error():
    def handler(request):
        return httpx.Response(401, json={"success": False, "message": "Invalid token"})

    with pytest.raises(AuthenticationError, match="Invalid token") as info:
        run(make_client(handler).list_phones())
    assert info.value.status == 401


def test_success_false_raises():
    def handler(request):
        return httpx.Response(200, json={"success": False, "message": "Phone not connected"})

    with pytest.raises(MaytapiError, match="Phone not connected"):
        run(make_client(handler).send_text(111, "905301234567", "x"))


def test_error_message_and_code_in_data():
    def handler(request):
        body = {"success": False, "data": {"type": "error", "message": "Lib not loaded", "code": "W05"}}
        return httpx.Response(200, json=body)

    with pytest.raises(MaytapiError) as info:
        run(make_client(handler).get_groups(111))
    assert info.value.message == "Lib not loaded (W05)"
    assert info.value.code == "W05"
    assert info.value.status == 200


def test_connection_error_wrapped():
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(MaytapiConnectionError):
        run(make_client(handler).list_phones())


def test_repr_masks_token():
    c = make_client(lambda r: httpx.Response(200, json={}))
    assert TOKEN not in repr(c)
