# maytapi · Python client for the Maytapi WhatsApp API

[![CI](https://github.com/maytapi-com/maytapi-python/actions/workflows/ci.yml/badge.svg)](https://github.com/maytapi-com/maytapi-python/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/maytapi.svg)](https://pypi.org/project/maytapi/)
[![Python](https://img.shields.io/pypi/pyversions/maytapi.svg)](https://pypi.org/project/maytapi/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**[Start free (3-day trial, no card)](https://console.maytapi.com/register?utm_source=pypi&utm_medium=readme&utm_campaign=python_sdk)**

Free sandbox: 5 numbers, no card — get your API key: https://console.maytapi.com/register?utm_source=pypi&utm_medium=readme&utm_campaign=python_sdk

Send WhatsApp messages from Python: text, images, documents, group messages, number checks,
and incoming messages and delivery receipts on a webhook. Sync client on `requests`, async
client on `httpx`, fully typed.

```bash
pip install maytapi
```

```python
from maytapi import Maytapi
client = Maytapi(product_id="YOUR_PRODUCT_ID", token="YOUR_API_TOKEN")
client.send_text("YOUR_PHONE_ID", "905301234567", "Hello from Python")
```

```python
from maytapi import webhook
event = webhook.parse(request_body)  # -> webhook.Message / webhook.Ack / webhook.Event
```

> Maytapi is an unofficial WhatsApp API and is not affiliated with WhatsApp or Meta.

## Contents

- [Setup](#setup)
- [Sending messages](#sending-messages)
- [Async client](#async-client)
- [API reference](#api-reference)
- [Receiving messages (webhooks)](#receiving-messages-webhooks)
- [Error handling](#error-handling)
- [Configuration](#configuration)
- [Development](#development)

## Setup

1. [Create a Maytapi account](https://console.maytapi.com/register?utm_source=pypi&utm_medium=readme&utm_campaign=python_sdk) and scan the QR code with your WhatsApp phone.
2. Copy your **Product ID** and **API token** from the console.
3. Find your **Phone ID** in the console next to the linked number, or with `client.list_phones()`.

```bash
pip install maytapi            # sync client (requests)
pip install "maytapi[async]"   # + async client (httpx)
```

Python 3.9 or newer. Credentials can also come from environment variables, so `Maytapi()` works:

```bash
export MAYTAPI_PRODUCT_ID=...
export MAYTAPI_TOKEN=...
```

## Sending messages

```python
from maytapi import Maytapi

client = Maytapi()                       # reads MAYTAPI_PRODUCT_ID / MAYTAPI_TOKEN
phone_id = client.list_phones()[0]["id"]

print(client.status(phone_id))           # connection state

# Text (number with country code; "+90 530 123 45 67" is normalized to "905301234567")
res = client.send_text(phone_id, "905301234567", "Your order #1042 has shipped")
msg_id = res["data"]["msgId"]

# Reply to (quote) a message
client.send_text(phone_id, "905301234567", "Thanks!", reply_to=incoming_message_id)

# Image / document from a public URL or base64 data
client.send_media(phone_id, "905301234567", "https://example.com/invoice-1042.pdf",
                  caption="Invoice #1042", filename="invoice-1042.pdf")

# Which numbers are on WhatsApp?
client.check_phones(phone_id, ["905301234567", "905307654321"])

# Groups
groups = client.get_groups(phone_id)
client.send_group(phone_id, "905301234567-1574073754@g.us", "Daily report is ready")

# Session screenshot (PNG bytes), useful to show the QR code
open("screen.png", "wb").write(client.screen(phone_id))
```

## Async client

Same methods, awaitable. Good for FastAPI, aiohttp and sending many messages at once.

```python
import asyncio
from maytapi import AsyncMaytapi

async def main():
    async with AsyncMaytapi() as client:
        numbers = ["905301111111", "905302222222", "905303333333"]
        await asyncio.gather(*(client.send_text("12345", n, "Hello!") for n in numbers))

asyncio.run(main())
```

## API reference

| Method | Maytapi endpoint | What it does |
|---|---|---|
| `list_phones()` | `GET /{product_id}/listPhones` | Phones (WhatsApp numbers) on your product |
| `status(phone_id)` | `GET /{product_id}/{phone_id}/status` | Connection state |
| `screen(phone_id)` | `GET /{product_id}/{phone_id}/screen` | Session screenshot as PNG bytes |
| `queue(phone_id)` | `GET /{product_id}/{phone_id}/queue` | Messages waiting to be sent |
| `send_text(phone_id, to, text, reply_to=None)` | `POST /{product_id}/{phone_id}/sendMessage` | Text message, optionally quoting a message |
| `send_media(phone_id, to, url_or_b64, caption=None, filename=None)` | `POST /{product_id}/{phone_id}/sendMessage` | Image, video, audio or document |
| `check_phones(phone_id, numbers)` | `POST /{product_id}/{phone_id}/checkPhones` | WhatsApp registration status of numbers |
| `get_groups(phone_id)` | `GET /{product_id}/{phone_id}/getGroups` | Groups the phone is in |
| `send_group(phone_id, group_id, text)` | `POST /{product_id}/{phone_id}/sendMessage` | Text to a group (`@g.us` added if missing) |
| `set_webhook(url)` | `POST /{product_id}/setWebhook` | Webhook for incoming messages and receipts |
| `webhook.parse(body)` | – | Typed `Message`, `Ack` or `Event` |

All other message types (location, vCard, polls, buttons, lists ...) are described in the
[API documentation](https://maytapi.com/whatsapp-api-documentation).

## Receiving messages (webhooks)

1. Expose an HTTPS endpoint.
2. Register it: `client.set_webhook("https://your-app.example.com/maytapi/webhook")`.
   **A product has a single webhook, so this replaces the current URL.**
3. Parse each request with `webhook.parse`:

```python
from maytapi import webhook

event = webhook.parse(raw_body)          # bytes, str or dict

if isinstance(event, webhook.Message) and not event.from_me:
    print(event.sender_phone, event.text, event.is_group)
elif isinstance(event, webhook.Ack):
    for r in event.receipts:
        print(r.msg_id, r.ack_type)      # e.g. "delivered", "read"
```

| Type | Fields |
|---|---|
| `Message` | `id`, `message_type`, `text`, `url`, `caption`, `filename`, `mime`, `from_me`, `user` (`id`, `name`, `phone`, `image`), `conversation`, `conversation_name`, `receiver`, `timestamp`, `quoted_id`, `is_group`, `sender_phone`, `body` |
| `Ack` | `receipts`: list of `Receipt` (`msg_id`, `chat_id`, `ack_type`, `ack_code`, `time`) |
| `Event` | any other event (status changes, live chat ...) |

All three also have `type`, `product_id`, `phone_id` and `raw` (the full original payload).

### Flask echo bot

```python
from flask import Flask, request
from maytapi import Maytapi, webhook

app = Flask(__name__)
client = Maytapi()

@app.post("/maytapi/webhook")
def maytapi_webhook():
    event = webhook.parse(request.get_data())
    if isinstance(event, webhook.Message) and not event.from_me and event.text:
        client.send_text(event.phone_id, event.conversation, f"You said: {event.text}")
    return {"ok": True}
```

### FastAPI echo bot

```python
from fastapi import FastAPI, Request
from maytapi import AsyncMaytapi, webhook

app = FastAPI()
client = AsyncMaytapi()

@app.post("/maytapi/webhook")
async def maytapi_webhook(request: Request):
    event = webhook.parse(await request.body())
    if isinstance(event, webhook.Message) and not event.from_me and event.text:
        await client.send_text(event.phone_id, event.conversation, f"You said: {event.text}")
    return {"ok": True}
```

Runnable versions are in [`examples/`](examples/). Return 200 quickly and do heavy work in the
background.

## Error handling

Every error is a `MaytapiError` with `status` (HTTP status or `None`), `message` and the raw
`response`. It is raised for HTTP errors and for `{"success": false}` responses.

```python
from maytapi import MaytapiError, AuthenticationError, RateLimitError

try:
    client.send_text(phone_id, "905301234567", "Hi")
except AuthenticationError:
    ...  # wrong product id or token (401/403)
except RateLimitError:
    ...  # 429, retry later
except MaytapiError as e:
    print(e.status, e.message, e.response)
```

| Exception | When |
|---|---|
| `AuthenticationError` | HTTP 401 / 403 |
| `NotFoundError` | HTTP 404 (unknown product or phone) |
| `RateLimitError` | HTTP 429 |
| `MaytapiConnectionError` | Network error or timeout |
| `MaytapiError` | Any other API error, including `{"success": false}` |

The API token is never written to logs, error messages or `repr()`; only a masked form
(`b267****efc1`) appears in the `maytapi` logger's debug output.

## Configuration

```python
Maytapi(
    product_id=None,      # or MAYTAPI_PRODUCT_ID
    token=None,           # or MAYTAPI_TOKEN
    base_url="https://api.maytapi.com/api",
    timeout=30.0,
    session=None,         # your own requests.Session (proxies, retries)
)
AsyncMaytapi(..., client=None)  # your own httpx.AsyncClient
```

## Development

```bash
git clone https://github.com/maytapi-com/maytapi-python
cd maytapi-python
pip install -e ".[dev]"
pytest
ruff check .
```

Tests mock HTTP with [`responses`](https://github.com/getsentry/responses) (sync) and
`httpx.MockTransport` (async); no real API calls are made. Releases are published to PyPI from
GitHub Releases with Trusted Publishing (`.github/workflows/publish.yml`).

## Links

- Guide: [Send a WhatsApp message with Python](https://maytapi.com/guides/send-whatsapp-message-python)
- API documentation: [maytapi.com/whatsapp-api-documentation](https://maytapi.com/whatsapp-api-documentation)
- **[Start free (3-day trial, no card)](https://console.maytapi.com/register?utm_source=pypi&utm_medium=readme&utm_campaign=python_sdk)**

MIT licensed · Maytapi team
