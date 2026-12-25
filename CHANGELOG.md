# Changelog

## 0.1.2

- Packaging metadata only, no code changes: new project links (Get API key, Pricing,
  Changelog), more keywords, and a sandbox note at the top of the README.

## 0.1.1

- Fix: errors returned under `data` (e.g. `getGroups` on a phone that is not connected:
  `{"success": false, "data": {"message": "Lib not loaded", "code": "W05"}}`) now raise
  `MaytapiError("Lib not loaded (W05)")` instead of a generic "request failed".
- New: `MaytapiError.code` holds the Maytapi error code when the API returns one.

## 0.1.0

- First release. Python 3.9+.
- `Maytapi` (requests) and `AsyncMaytapi` (httpx) clients: `list_phones`, `status`, `screen`,
  `queue`, `send_text` (with `reply_to`), `send_media`, `check_phones`, `get_groups`,
  `send_group`, `set_webhook`.
- `webhook.parse` returns typed `Message`, `Ack` or `Event` objects.
- `MaytapiError(status, message)` and subclasses `AuthenticationError`, `NotFoundError`,
  `RateLimitError`, `MaytapiConnectionError`. API token is masked in logs and `repr`.
