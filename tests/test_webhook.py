import json

import pytest

from maytapi import MaytapiError, webhook

# Payloads below are the examples from the Maytapi API reference (/setWebhook → Callbacks).
MESSAGE_EVENT = {
    "product_id": "dc01968f-0000-0000-0000-7cfcf51aa423",
    "phone_id": "25312",
    "message": {"id": "3EB081AF26FADE6416D8", "type": "text", "text": "Message Text", "fromMe": False, "mentions": []},
    "user": {"id": "905301234567@c.us", "name": "UserName", "phone": "905301234567", "image": "https://pps.whatsapp.net/v/x"},
    "conversation": "905301234567@c.us",
    "receiver": "905307654321",
    "timestamp": 1574081887,
    "type": "message",
    "reply": "https://maytapi.com/api/dc01968f/12/sendMessage",
    "quoted": {"id": "3EB0QUOTED", "type": "text", "text": "Earlier", "timestamp": 1574098389},
}

ACK_EVENT = {
    "type": "ack",
    "product_id": "dc01968f-0000-0000-0000-7cfcf51aa423",
    "data": [
        {"ackType": "delivered", "ackCode": 1, "chatId": "905301234567@c.us",
         "msgId": "3EB081AF26FADE6416D8", "time": 1586874663, "deleteType": "everyone"}
    ],
}


@pytest.mark.parametrize("payload", [MESSAGE_EVENT, json.dumps(MESSAGE_EVENT), json.dumps(MESSAGE_EVENT).encode()])
def test_parse_message_from_dict_str_bytes(payload):
    ev = webhook.parse(payload)
    assert isinstance(ev, webhook.Message)
    assert ev.type == "message"
    assert ev.message_type == "text"
    assert ev.text == ev.body == "Message Text"
    assert not ev.from_me
    assert not ev.is_group
    assert ev.sender_phone == "905301234567"
    assert ev.user.name == "UserName"
    assert ev.phone_id == "25312"
    assert ev.timestamp == 1574081887
    assert ev.quoted_id == "3EB0QUOTED"
    assert ev.raw["receiver"] == "905307654321"


def test_parse_group_media_message():
    ev = webhook.parse({
        "type": "message",
        "conversation": "905301234567-1574073754@g.us",
        "message": {"type": "image", "url": "https://cdn/x.jpg", "caption": "Look", "fromMe": True},
        "user": {"phone": "905300000000"},
    })
    assert isinstance(ev, webhook.Message)
    assert ev.is_group and ev.from_me
    assert ev.url == "https://cdn/x.jpg"
    assert ev.text is None and ev.body == "Look"


def test_parse_ack():
    ev = webhook.parse(ACK_EVENT)
    assert isinstance(ev, webhook.Ack)
    r = ev.receipts[0]
    assert (r.msg_id, r.chat_id, r.ack_type, r.ack_code, r.time) == (
        "3EB081AF26FADE6416D8", "905301234567@c.us", "delivered", 1, 1586874663)


def test_parse_other_event_is_generic():
    ev = webhook.parse({"type": "status", "phone_id": 1, "status": "active"})
    assert type(ev) is webhook.Event
    assert ev.phone_id == "1"
    assert ev.raw["status"] == "active"


@pytest.mark.parametrize("bad", ["not json", "[1, 2]", b"\xff\xfe"])
def test_parse_rejects_invalid(bad):
    with pytest.raises(MaytapiError):
        webhook.parse(bad)
