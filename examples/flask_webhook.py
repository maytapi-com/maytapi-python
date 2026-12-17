"""Flask echo bot for Maytapi webhooks.

    pip install maytapi flask
    export MAYTAPI_PRODUCT_ID=... MAYTAPI_TOKEN=...
    python examples/flask_webhook.py
    # expose port 5000 over HTTPS (e.g. a tunnel) and register it once.
    # Note: a product has one webhook; set_webhook replaces the current URL.
    python -c "from maytapi import Maytapi; Maytapi().set_webhook('https://<tunnel>/maytapi/webhook')"
"""

import logging

from flask import Flask, request

from maytapi import Maytapi, MaytapiError, webhook

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("maytapi-webhook")

app = Flask(__name__)
client = Maytapi()


@app.post("/maytapi/webhook")
def maytapi_webhook():
    try:
        event = webhook.parse(request.get_data())
    except MaytapiError as exc:
        log.warning("bad webhook body: %s", exc)
        return {"ok": False}, 400

    if isinstance(event, webhook.Message) and not event.from_me and event.text:
        log.info("%s: %s", event.sender_phone, event.text)
        try:
            client.send_text(event.phone_id, event.conversation, f"You said: {event.text}",
                             reply_to=event.id)
        except MaytapiError as exc:
            log.error("reply failed: %s", exc)
    elif isinstance(event, webhook.Ack):
        for r in event.receipts:
            log.info("message %s is %s", r.msg_id, r.ack_type)

    return {"ok": True}


if __name__ == "__main__":
    app.run(port=5000)
