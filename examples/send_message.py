"""Minimal send example.

    export MAYTAPI_PRODUCT_ID=... MAYTAPI_TOKEN=...
    python examples/send_message.py 905301234567 "Hello from Python"
"""

import sys

from maytapi import Maytapi, MaytapiError


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    to, text = sys.argv[1], " ".join(sys.argv[2:])
    try:
        with Maytapi() as client:
            phone_id = client.list_phones()[0]["id"]
            print("status:", client.status(phone_id))
            print("sent:", client.send_text(phone_id, to, text))
    except (MaytapiError, IndexError, KeyError) as exc:
        print("error:", exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
