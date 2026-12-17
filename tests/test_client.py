import json
import logging

import pytest
import requests
import responses

from maytapi import (
    AuthenticationError,
    Maytapi,
    MaytapiConnectionError,
    MaytapiError,
    NotFoundError,
    RateLimitError,
)

BASE = "https://api.maytapi.com/api/prod-1"
TOKEN = "b267697c-1111-2222-3333-2435e812efc1"


@pytest.fixture
def client():
    return Maytapi(product_id="prod-1", token=TOKEN)


def last_body():
    return json.loads(responses.calls[-1].request.body)


@responses.activate
def test_list_phones_sends_auth_header(client):
    responses.get(f"{BASE}/listPhones", json=[{"id": 111, "number": "905301112233"}])
    assert client.list_phones()[0]["id"] == 111
    req = responses.calls[0].request
    assert req.headers["x-maytapi-key"] == TOKEN
    assert req.headers["User-Agent"].startswith("maytapi-python/")


@responses.activate
def test_status_and_queue(client):
    responses.get(f"{BASE}/111/status", json={"success": True, "status": {"state": "CONNECTED"}})
    responses.get(f"{BASE}/111/queue", json={"success": True, "data": {"count": 0}})
    assert client.status(111)["status"]["state"] == "CONNECTED"
    assert client.queue("111")["data"]["count"] == 0


@responses.activate
def test_screen_returns_png_bytes(client):
    png = b"\x89PNG\r\n\x1a\nfake"
    responses.get(f"{BASE}/111/screen", body=png, content_type="image/png")
    assert client.screen(111) == png


@responses.activate
def test_screen_json_error_still_raises(client):
    responses.get(f"{BASE}/111/screen", json={"success": False, "message": "Phone not found"}, status=404)
    with pytest.raises(NotFoundError):
        client.screen(111)


@responses.activate
def test_send_text_normalizes_number_and_reply_to(client):
    responses.post(f"{BASE}/111/sendMessage", json={"success": True, "data": {"chatId": "x", "msgId": "m1"}})
    res = client.send_text(111, "+90 (530) 123-45-67", "Hello", reply_to="false_905301234567@c.us_3EB0")
    assert res["data"]["msgId"] == "m1"
    assert last_body() == {
        "to_number": "905301234567",
        "type": "text",
        "message": "Hello",
        "reply_to": "false_905301234567@c.us_3EB0",
    }


@responses.activate
def test_send_media_matches_api_reference(client):
    # Maytapi reference: message = URL/base64, text = caption, filename = custom name
    responses.post(f"{BASE}/111/sendMessage", json={"success": True})
    client.send_media(111, "905301234567@c.us", "https://x.io/demo.txt", caption="Invoice", filename="demo.txt")
    assert last_body() == {
        "to_number": "905301234567@c.us",
        "type": "media",
        "message": "https://x.io/demo.txt",
        "text": "Invoice",
        "filename": "demo.txt",
    }
    client.send_media(111, "905301234567", "data:image/png;base64,AAAA")
    assert last_body() == {"to_number": "905301234567", "type": "media", "message": "data:image/png;base64,AAAA"}


@responses.activate
def test_send_group_appends_suffix(client):
    responses.post(f"{BASE}/111/sendMessage", json={"success": True})
    client.send_group(111, "905301234567-1574073754", "Hi group")
    assert last_body()["to_number"] == "905301234567-1574073754@g.us"
    client.send_group(111, "905301234567-1574073754@g.us", "Again")
    assert last_body()["to_number"] == "905301234567-1574073754@g.us"


@responses.activate
def test_check_phones(client):
    responses.post(f"{BASE}/111/checkPhones", json={"success": True, "data": [{"status": "valid", "valid": True}]})
    res = client.check_phones(111, ["+90 530 123 45 67", "9053012345679"])
    assert last_body() == {"numbers": ["905301234567", "9053012345679"]}
    assert res["data"][0]["valid"] is True
    client.check_phones(111, "905301234567")
    assert last_body() == {"numbers": ["905301234567"]}


@responses.activate
def test_get_groups(client):
    responses.get(f"{BASE}/111/getGroups", json={"success": True, "data": [{"id": "1@g.us"}]})
    assert client.get_groups(111)["data"][0]["id"] == "1@g.us"


@responses.activate
def test_set_webhook(client):
    responses.post(f"{BASE}/setWebhook", json={"pid": "prod-1", "webhook": "https://example.com/hook"})
    assert client.set_webhook("https://example.com/hook")["webhook"] == "https://example.com/hook"
    assert last_body() == {"webhook": "https://example.com/hook"}


def test_set_webhook_rejects_bad_url(client):
    with pytest.raises(MaytapiError):
        client.set_webhook("example.com/hook")


@pytest.mark.parametrize(
    "status,exc",
    [(401, AuthenticationError), (403, AuthenticationError), (404, NotFoundError),
     (429, RateLimitError), (500, MaytapiError)],
)
@responses.activate
def test_http_errors_map_to_exceptions(client, status, exc):
    responses.get(f"{BASE}/listPhones", json={"success": False, "message": "nope"}, status=status)
    with pytest.raises(exc) as info:
        client.list_phones()
    assert info.value.status == status
    assert info.value.message == "nope"
    assert info.value.response == {"success": False, "message": "nope"}


@responses.activate
def test_success_false_with_200_raises(client):
    responses.post(f"{BASE}/111/sendMessage", json={"success": False, "message": "Phone not connected"})
    with pytest.raises(MaytapiError, match="Phone not connected") as info:
        client.send_text(111, "905301234567", "x")
    assert info.value.status == 200


@responses.activate
def test_error_message_and_code_in_data(client):
    # Phone not connected: getGroups answers HTTP 200 with the error under "data".
    body = {"success": False, "data": {"type": "error", "message": "Lib not loaded", "code": "W05"}}
    responses.get(f"{BASE}/111/getGroups", json=body)
    with pytest.raises(MaytapiError) as info:
        client.get_groups(111)
    assert info.value.message == "Lib not loaded (W05)"
    assert info.value.code == "W05"
    assert info.value.status == 200
    assert info.value.response == body
    assert str(info.value) == "[200] Lib not loaded (W05)"


@responses.activate
def test_non_json_error_body(client):
    responses.get(f"{BASE}/listPhones", body="Bad Gateway", status=502)
    with pytest.raises(MaytapiError, match="Bad Gateway"):
        client.list_phones()


@responses.activate
def test_connection_error_is_wrapped(client):
    responses.get(f"{BASE}/listPhones", body=requests.ConnectionError("down"))
    with pytest.raises(MaytapiConnectionError) as info:
        client.list_phones()
    assert info.value.status is None


def test_phone_id_required():
    c = Maytapi(product_id="p", token=TOKEN)
    for bad in (None, "", "  "):
        with pytest.raises(MaytapiError, match="phone_id"):
            c.send_text(bad, "905301234567", "x")


def test_credentials_from_env(monkeypatch):
    monkeypatch.setenv("MAYTAPI_PRODUCT_ID", "envprod")
    monkeypatch.setenv("MAYTAPI_TOKEN", TOKEN)
    assert Maytapi().product_id == "envprod"


def test_missing_credentials(monkeypatch):
    monkeypatch.delenv("MAYTAPI_PRODUCT_ID", raising=False)
    monkeypatch.delenv("MAYTAPI_TOKEN", raising=False)
    with pytest.raises(MaytapiError):
        Maytapi()


def test_invalid_number_and_empty_text(client):
    with pytest.raises(MaytapiError):
        client.send_text(111, "abc", "x")
    with pytest.raises(MaytapiError):
        client.send_text(111, "905301234567", "")


def test_token_is_masked_in_repr(client):
    text = repr(client)
    assert TOKEN not in text
    assert "b267****efc1" in text


@responses.activate
def test_token_is_masked_in_logs(client, caplog):
    responses.get(f"{BASE}/listPhones", json=[])
    with caplog.at_level(logging.DEBUG, logger="maytapi"):
        client.list_phones()
    assert "b267****efc1" in caplog.text
    assert TOKEN not in caplog.text


@responses.activate
def test_token_not_in_error(client):
    responses.get(f"{BASE}/listPhones", body=requests.ConnectionError(f"failed with {TOKEN}"))
    with pytest.raises(MaytapiConnectionError) as info:
        client.list_phones()
    assert TOKEN not in str(info.value)


def test_context_manager_closes_own_session_only(monkeypatch):
    closed = []
    with Maytapi(product_id="p", token="t") as c:
        monkeypatch.setattr(c._session, "close", lambda: closed.append(True))
    assert closed == [True]

    external = requests.Session()
    monkeypatch.setattr(external, "close", lambda: closed.append("external"))
    with Maytapi(product_id="p", token="t", session=external):
        pass
    assert "external" not in closed
