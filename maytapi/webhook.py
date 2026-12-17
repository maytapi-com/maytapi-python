"""Parse incoming Maytapi webhook payloads into typed objects.

Usage::

    from maytapi import webhook

    event = webhook.parse(request.get_data())   # bytes, str or dict
    if isinstance(event, webhook.Message) and not event.from_me:
        print(event.sender_phone, event.text)
    elif isinstance(event, webhook.Ack):
        for r in event.receipts:
            print(r.msg_id, r.ack_type)

``parse`` returns :class:`Message` for ``type == "message"``, :class:`Ack` for
``type == "ack"`` and :class:`Event` for anything else (status changes, live
chat ...). Every object keeps the full original payload in ``raw``.
"""

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Union

from .errors import MaytapiError


def _str(v: Any) -> Optional[str]:
    return None if v is None else str(v)


def _int(v: Any) -> Optional[int]:
    try:
        return None if v is None else int(v)
    except (TypeError, ValueError):
        return None


@dataclass
class User:
    id: Optional[str] = None
    name: Optional[str] = None
    phone: Optional[str] = None
    image: Optional[str] = None

    @classmethod
    def _from(cls, d: Any) -> Optional["User"]:
        if not isinstance(d, Mapping):
            return None
        return cls(_str(d.get("id")), _str(d.get("name")), _str(d.get("phone")), _str(d.get("image")))


@dataclass
class Event:
    """Any webhook event. Base class of :class:`Message` and :class:`Ack`."""

    type: Optional[str]
    product_id: Optional[str] = None
    phone_id: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class Message(Event):
    """Incoming (or, with ``from_me``, outgoing) message."""

    id: Optional[str] = None
    message_type: Optional[str] = None  # text, image, video, document, ...
    text: Optional[str] = None
    url: Optional[str] = None
    caption: Optional[str] = None
    filename: Optional[str] = None
    mime: Optional[str] = None
    from_me: bool = False
    user: Optional[User] = None
    conversation: Optional[str] = None
    conversation_name: Optional[str] = None
    receiver: Optional[str] = None
    timestamp: Optional[int] = None
    quoted_id: Optional[str] = None

    @property
    def is_group(self) -> bool:
        return bool(self.conversation and self.conversation.endswith("@g.us"))

    @property
    def sender_phone(self) -> Optional[str]:
        return self.user.phone if self.user else None

    @property
    def body(self) -> Optional[str]:
        """Text of a text message, or caption of a media message."""
        return self.text or self.caption


@dataclass
class Receipt:
    msg_id: Optional[str] = None
    chat_id: Optional[str] = None
    ack_type: Optional[str] = None  # sent, delivered, read, ...
    ack_code: Optional[int] = None
    time: Optional[int] = None


@dataclass
class Ack(Event):
    """Delivery / read receipts for messages you sent."""

    receipts: List[Receipt] = field(default_factory=list)


WebhookEvent = Union[Message, Ack, Event]


def _to_dict(payload: Union[bytes, str, Mapping[str, Any]]) -> Dict[str, Any]:
    if isinstance(payload, (bytes, bytearray)):
        try:
            payload = payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise MaytapiError("webhook payload is not UTF-8") from exc
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError as exc:
            raise MaytapiError(f"webhook payload is not valid JSON: {exc}") from exc
    if not isinstance(payload, Mapping):
        raise MaytapiError("webhook payload must be a JSON object")
    return dict(payload)


def parse(payload: Union[bytes, str, Mapping[str, Any]]) -> WebhookEvent:
    """Turn a webhook body into :class:`Message`, :class:`Ack` or :class:`Event`.

    Accepts the raw request body (``bytes``/``str``) or a decoded ``dict``.
    Raises :class:`MaytapiError` when the body is not a JSON object.
    """
    data = _to_dict(payload)
    etype = _str(data.get("type"))
    base = dict(
        type=etype,
        product_id=_str(data.get("product_id")),
        phone_id=_str(data.get("phone_id")),
        raw=data,
    )

    if etype == "message" and isinstance(data.get("message"), Mapping):
        msg = data["message"]
        quoted = data.get("quoted")
        return Message(
            **base,
            id=_str(msg.get("id")),
            message_type=_str(msg.get("type")),
            text=_str(msg.get("text")),
            url=_str(msg.get("url")),
            caption=_str(msg.get("caption")),
            filename=_str(msg.get("filename")),
            mime=_str(msg.get("mime")),
            from_me=bool(msg.get("fromMe", False)),
            user=User._from(data.get("user")),
            conversation=_str(data.get("conversation")),
            conversation_name=_str(data.get("conversation_name")),
            receiver=_str(data.get("receiver")),
            timestamp=_int(data.get("timestamp")),
            quoted_id=_str(quoted.get("id")) if isinstance(quoted, Mapping) else None,
        )

    if etype == "ack":
        items = data.get("data")
        items = items if isinstance(items, list) else [items] if isinstance(items, Mapping) else []
        receipts = [
            Receipt(
                msg_id=_str(r.get("msgId")),
                chat_id=_str(r.get("chatId")),
                ack_type=_str(r.get("ackType")),
                ack_code=_int(r.get("ackCode")),
                time=_int(r.get("time")),
            )
            for r in items
            if isinstance(r, Mapping)
        ]
        return Ack(**base, receipts=receipts)

    return Event(**base)


__all__ = ["parse", "Event", "Message", "Ack", "Receipt", "User", "WebhookEvent"]
