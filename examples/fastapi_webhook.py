"""FastAPI echo bot for Maytapi webhooks (async client).

    pip install "maytapi[async]" fastapi uvicorn
    export MAYTAPI_PRODUCT_ID=... MAYTAPI_TOKEN=...
    uvicorn examples.fastapi_webhook:app --port 8000
    # expose port 8000 over HTTPS and register it once with Maytapi().set_webhook(url)
    # (a product has one webhook; set_webhook replaces the current URL)
"""

import logging
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request

from maytapi import AsyncMaytapi, MaytapiError, webhook

log = logging.getLogger("maytapi-webhook")
client: AsyncMaytapi


@asynccontextmanager
async def lifespan(_: FastAPI):
    global client
    client = AsyncMaytapi()
    yield
    await client.aclose()


app = FastAPI(lifespan=lifespan)


async def reply(event: webhook.Message) -> None:
    try:
        await client.send_text(event.phone_id, event.conversation, f"You said: {event.text}",
                               reply_to=event.id)
    except MaytapiError as exc:
        log.error("reply failed: %s", exc)


@app.post("/maytapi/webhook")
async def maytapi_webhook(request: Request, background: BackgroundTasks):
    try:
        event = webhook.parse(await request.body())
    except MaytapiError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if isinstance(event, webhook.Message) and not event.from_me and event.text:
        # Answer the webhook immediately, send the reply afterwards.
        background.add_task(reply, event)
    return {"ok": True}
