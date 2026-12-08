"""Builds a sample payment_success event, signs it the way Nomba does, and POSTs it to the
locally-running server -- so you can see verify_signature() accept a real signature without
waiting for Nomba to actually send one.

Usage: uv run python scripts/send_test_webhook.py
       uv run python scripts/send_test_webhook.py --bad-signature
(server must already be running via `uv run uvicorn webhooks_example.main:app` or `uv run python -m webhooks_example.main`)
"""

import base64
import hashlib
import hmac
import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any

sys.path.insert(0, "src")
from webhooks_example.config import settings

PORT = settings.port
URL = f"http://localhost:{PORT}/v1/webhooks/nomba"


def main() -> None:
    use_bad_signature = "--bad-signature" in sys.argv

    now_ms = int(time.time() * 1000)
    event: dict[str, Any] = {
        "event_type": "payment_success",
        "requestId": f"test-{now_ms}",
        "data": {
            "merchant": {"userId": "test-user", "walletId": "test-wallet"},
            "transaction": {
                "transactionId": f"txn-{now_ms}",
                "type": "bank_transfer",
                "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "responseCode": "00",
            },
        },
    }

    # Same signing string verify_signature() checks against: see nomba.lib.webhooks.
    timestamp = str(now_ms)
    merchant = event["data"]["merchant"]
    tx = event["data"]["transaction"]
    signed = ":".join(
        [
            event["event_type"],
            event["requestId"],
            merchant["userId"],
            merchant["walletId"],
            tx["transactionId"],
            tx["type"],
            tx["time"],
            tx["responseCode"],
            timestamp,
        ]
    )
    digest = hmac.new(
        settings.nomba_webhook_secret.encode(), signed.encode(), hashlib.sha256
    ).digest()
    valid_signature = base64.b64encode(digest).decode()
    # Flip a character so it's the right shape but won't match -- same as a wrong/rotated secret would produce.
    signature = (
        valid_signature[:-1] + ("B" if valid_signature[-1] == "A" else "A")
        if use_bad_signature
        else valid_signature
    )

    if use_bad_signature:
        print("Sending with a tampered signature -- expect a 401.")

    body = json.dumps(event).encode()
    request = urllib.request.Request(
        URL,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "nomba-signature": signature,
            "nomba-timestamp": timestamp,
        },
    )
    try:
        with urllib.request.urlopen(request) as response:
            print(f"{response.status} {response.reason}")
            print(response.read().decode())
    except urllib.error.HTTPError as error:
        print(f"{error.code} {error.reason}")
        print(error.read().decode())


if __name__ == "__main__":
    main()
