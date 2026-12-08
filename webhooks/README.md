# webhooks

A small FastAPI server for exercising the [`nomba`](https://developer.nomba.com)
Python SDK: it initiates bank transfers and receives, verifies, and handles the
asynchronous webhooks Nomba sends back about them (success, pending, refund, etc).

## Requirements

- **Python 3.12+** and [uv](https://docs.astral.sh/uv/).
- A **Nomba sandbox account** with API credentials (account ID, client ID,
  client secret, and a webhook signature key).
- A **public URL** if you want Nomba to actually deliver webhooks to this
  server (e.g. [ngrok](https://ngrok.com) or [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/))
  — Nomba can't reach `localhost`.

## Setup

1. Install dependencies:

   ```bash
   uv sync
   ```

2. Copy the env template and fill in your sandbox credentials:

   ```bash
   cp .env.example .env
   ```

   | Variable | Required | Default | Description |
   | --- | --- | --- | --- |
   | `PORT` | no | `43902` | Port the HTTP server listens on |
   | `NOMBA_ACCOUNT_ID` | yes | — | Your Nomba parent account ID |
   | `NOMBA_CLIENT_ID` | yes | — | API client ID |
   | `NOMBA_CLIENT_SECRET` | yes | — | API client secret |
   | `NOMBA_ENVIRONMENT` | no | `sandbox` | `sandbox` or `production` — must match your credentials |
   | `NOMBA_WEBHOOK_SECRET` | yes | — | The signature key configured on your webhook subscription; used to verify incoming webhooks |
   | `DATABASE_PATH` | no | `./webhooks_example.db` | Where the local SQLite database file is created — see [Database](#database) |
   | `CORS_ALLOWED_ORIGINS` | no | (none) | Comma-separated list of origins allowed to call this API from a browser |

   Every variable is validated at boot (via `pydantic-settings` in
   `src/webhooks_example/config.py`): a missing or malformed value crashes the
   process immediately with a clear error instead of failing later, mid-request.

3. Start the server:

   ```bash
   uv run python -m webhooks_example.main
   ```

On boot the server prints every registered route:

```
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap] Server is running on port 43902
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap] Available routes:
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/transfers/banks
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/transfers/lookup-bank-account
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/transfers
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/transfers/{transfer_id}
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/webhooks/nomba
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/webhooks/repush
```

## Scripts

| Command | What it does |
| --- | --- |
| `uv run python -m webhooks_example.main` | Runs the server |
| `uv run python scripts/send_test_webhook.py` | Sends a signed sample `payment_success` event to the running server, to exercise `verify_signature` without waiting on Nomba — see [Webhooks](#webhooks) |
| `uv run python scripts/send_test_webhook.py --bad-signature` | Same, but with a tampered signature — confirms the `401` rejection path |
| `uv run pytest` | Runs the test suite |

## Database

Every bank transfer gets a row in a local SQLite database (`DATABASE_PATH`,
default `./webhooks_example.db`), via Python's built-in `sqlite3` — no ORM,
no build step. `src/webhooks_example/database.py` opens the connection and
applies `src/webhooks_example/schema.sql` (idempotent `CREATE TABLE IF NOT
EXISTS` statements) on every boot, so `uv sync && uv run python -m
webhooks_example.main` works with no extra migration step. Two tables:

- `transfers` — `reference` = the `merchantTxRef` you chose, `transaction_id`
  = Nomba's own id once known, `status`, `request_payload`/`response_payload`
  as JSON, timestamps.
- `webhook_deliveries` — every webhook delivery, see below.

**When rows get written:**

- `initiate_transfer` inserts a row from whichever of `bank_transfer`'s
  `on_success`/`on_pending`/`on_failed` callbacks runs (`src/webhooks_example/transfers/service.py`,
  the same `TODO`-marked extension point mentioned under
  [Transfer outcomes](#transfer-outcomes)) — now persisting instead of only logging.
- `get_transfer_details` refreshes that row with whatever the requery call returns.
- `handle_webhook_event` updates the matching `transfers` row when a webhook
  arrives — or inserts one if there wasn't a prior local row (e.g. a payout
  event), so nothing delivered is ever dropped. A transfer that resolved
  *pending* has no `transaction_id` yet (Nomba only returns `status` for that
  case), so the match is by `merchantTxRef` first — carried in
  `payout_success`/`payout_refund` events — falling back to `transaction_id`
  for events that don't carry it. Matching only on `transaction_id` would miss
  the pending row and insert a duplicate once the real id arrived.

**Every webhook delivery is also logged**, independent of whether it matched
a transfer: `handle_webhook` in
[`webhooks/router.py`](src/webhooks_example/webhooks/router.py) writes a
`webhook_deliveries` row for every request — accepted or rejected — via
`log_delivery` in
[`webhooks/service.py`](src/webhooks_example/webhooks/service.py), *before*
checking the signature, so a rejected delivery (`signature_valid: false`,
`status: 'rejected'`) still leaves a durable record of exactly what was sent,
not just a console line that's lost on restart. Once accepted, the row is
marked `status: 'processed'` after `handle_webhook_event` runs, or
`status: 'failed'` (with the error message) if it raises.

This is deliberately decoupled from the `transfers` table: a future
**processor** — a separate worker, cron job, or queue consumer — could poll
`webhook_deliveries` for `status = 'received'` rows and apply them to
`transfers` asynchronously, instead of (or alongside) today's synchronous
call inside the request. No code here does that yet; the schema and status
lifecycle just leave room for it.

## API reference

All routes are mounted under the `/v1` prefix.

### `GET /v1/transfers/banks`

Lists the banks usable as a transfer destination.

```bash
curl http://localhost:43902/v1/transfers/banks
```

### `POST /v1/transfers/lookup-bank-account`

Resolves an account number to its account name. Always call this before
`initiate_transfer` to confirm the destination account is valid.

```bash
curl -X POST http://localhost:43902/v1/transfers/lookup-bank-account \
  -H "Content-Type: application/json" \
  -d '{"accountNumber": "1234567890", "bankCode": "044"}'
```

| Field | Type | Rule |
| --- | --- | --- |
| `accountNumber` | string | exactly 10 characters |
| `bankCode` | string | 3–6 characters |

### `POST /v1/transfers`

Initiates a bank transfer.

```bash
curl -X POST http://localhost:43902/v1/transfers \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 1000,
    "accountNumber": "1234567890",
    "accountName": "Jane Doe",
    "bankCode": "044",
    "merchantTxRef": "txn-001"
  }'
```

| Field | Type | Rule |
| --- | --- | --- |
| `amount` | number | positive |
| `accountNumber` | string | exactly 10 characters |
| `accountName` | string | required |
| `bankCode` | string | 3–6 characters |
| `merchantTxRef` | string | required — your idempotency key. Reuse the same value when retrying a *pending* transfer; use a new one only after a transfer has definitively failed or been refunded. |
| `senderName` | string | optional |
| `narration` | string | optional |

The response is whatever `on_success`/`on_pending`/`on_failed` resolves to
(see [Transfer outcomes](#transfer-outcomes) below).

### `GET /v1/transfers/{transfer_id}`

Looks up a transfer's current status by the session ID returned with the
transfer response (there's no separate "transfer ID" — this app doesn't
have a list endpoint either, since the SDK has none to back it).

```bash
curl http://localhost:43902/v1/transfers/<session-id>
```

### `POST /v1/webhooks/nomba`

Where Nomba delivers webhook events. Not meant to be called directly — see
[Webhooks](#webhooks) below.

### `POST /v1/webhooks/repush`

Asks Nomba to resend one previously-delivered event — useful after fixing a
bug in the handler, so you don't have to wait for Nomba's own retry window.
Calls `client.webhooks.repush()`.

```bash
curl -X POST http://localhost:43902/v1/webhooks/repush \
  -H "Content-Type: application/json" \
  -d '{"hookRequestId": "<id from client.webhooks.event_logs()>"}'
```

| Field | Type | Rule |
| --- | --- | --- |
| `hookRequestId` | string | required — an event log's `hookRequestId`, from `client.webhooks.event_logs()` |

Every successful response is wrapped the same way:

```json
{
  "message": "Request successful",
  "timestamp": "2026-12-02T12:00:00.000000+00:00",
  "status": "success",
  "data": { "...": "..." }
}
```

and every error is wrapped consistently, with a status code that matches the
failure (`400` for a bad request body, `401` for a bad webhook signature,
`500` for anything unexpected):

```json
{
  "statusCode": 400,
  "message": ["hookRequestId Field required"],
  "error": "Bad Request"
}
```

## Transfer outcomes

Every money-moving call the SDK makes resolves to exactly one of three
outcomes, handled by the `on_success`/`on_pending`/`on_failed` callbacks
passed to `client.transfers.bank_transfer()` in
[`src/webhooks_example/transfers/service.py`](src/webhooks_example/transfers/service.py):

| Outcome | Meaning | What this app currently does |
| --- | --- | --- |
| `success` | Done | Logs it, persists it, and returns the result |
| `pending` | Not final — still processing, or an undocumented code | Logs and persists it; **wait for the webhook or requery, never retry under a new reference** |
| `failed` | A definite rejection | Logs a warning and persists it |

The `TODO` in that file is where you'd plug in notifications or a requery job.

## Webhooks

`POST /v1/webhooks/nomba` verifies the `nomba-signature`/`nomba-timestamp`
headers against `NOMBA_WEBHOOK_SECRET` before doing anything else, using the
SDK's `verify_signature`. An invalid signature gets a `401` and the event is
never processed. A valid one is handed to
[`src/webhooks_example/webhooks/service.py`](src/webhooks_example/webhooks/service.py),
which updates the matching `transfers` row — same `TODO` situation as the
transfer callbacks for anything beyond that.

To receive real webhooks locally:

1. Start a tunnel: `ngrok http 43902` (or your configured `PORT`).
2. In the Nomba dashboard, under **Developer → Webhook Setup**, set the URL
   to `https://<your-tunnel-domain>/v1/webhooks/nomba`, and set the
   signature key to the same value as your `NOMBA_WEBHOOK_SECRET`.
3. Subscribe to the events you care about (e.g. `payout_success`,
   `payout_failed`, `payout_refund`).

Nomba retries failed/missed deliveries on its own. For a manual resend, this
app exposes `POST /v1/webhooks/repush` (see [above](#post-v1webhooksrepush)),
backed by `client.webhooks.repush()`; find the `hookRequestId` to repush via
`client.webhooks.event_logs()`, which isn't exposed as a route here but is
available wherever `nomba_client.py`'s client is imported. `client.webhooks.replay()`
(resend every matching event in a time window) is also available on the SDK
but not wired up as a route.

### Testing signature verification without a real webhook

`scripts/send_test_webhook.py` builds a sample `payment_success` event, signs
it exactly the way Nomba does (HMAC-SHA256 of the documented field string,
base64-encoded), and POSTs it to your running server's `/v1/webhooks/nomba`.
Useful for confirming `verify_signature` and your handler work before wiring
up a real tunnel:

```bash
uv run python -m webhooks_example.main       # in one terminal
uv run python scripts/send_test_webhook.py   # in another
```

A successful run gets back `{"data": {"received": true}}`. To see the
rejection path instead, run with `--bad-signature` — it sends the same event
with a deliberately tampered `nomba-signature` and gets back
`401 { "message": "Invalid webhook signature" }`, the same way a wrong or
rotated webhook secret would.

## Project structure

```
src/webhooks_example/
├── main.py                 # entry point: inits the db, prints routes, runs uvicorn
├── app.py                  # FastAPI app: middleware + route mounting
├── config.py                # validated environment variables (pydantic-settings)
├── logger.py                 # Nest-style console logger, on top of stdlib logging
├── request_logger.py          # logs every request's method/path/status/duration
├── responses.py               # shared success/error JSON envelopes + exception handlers
├── database.py                 # opens the sqlite connection, applies schema.sql on boot
├── schema.sql                   # table definitions (transfers, webhook_deliveries)
├── nomba_client.py               # the shared, configured SDK client
├── transfers/
│   ├── router.py                 # /v1/transfers routes
│   ├── schemas.py                 # request body models
│   └── service.py                  # calls the Nomba SDK, persists outcomes
└── webhooks/
    ├── router.py                    # /v1/webhooks routes
    ├── schemas.py                    # request body models
    └── service.py                     # verifies/persists/dispatches webhook events
```

Each domain follows a **router → service** split: routers only know about the
HTTP request/response, services only know about the Nomba SDK and the
database.

## Logging

Console output is formatted to look like NestJS's default logger (colored
level, pid, timestamp, `[Context]` tag) via the small `get_logger()` helper
in `src/webhooks_example/logger.py`, built on stdlib `logging`. The global
exception handler in `responses.py` logs every unhandled error server-side
(method, path, message) before responding to the client.

Two more things get logged automatically:

- **Every request's timing**, via `request_logger.py`'s middleware: `METHOD
  path statusCode durationMs` once the response finishes, e.g.
  `[HTTP] POST /v1/webhooks/nomba 200 1.8ms`.
- **The raw webhook payload**, logged by `handle_webhook` *before* checking
  the signature — so a rejected delivery still leaves a record of what was
  sent and why it failed.

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| Crash on boot with a pydantic validation error | A required env var is missing — check `.env` against the table above |
| `TokenError` on any `/v1/transfers/*` call | Wrong credentials, or `NOMBA_ENVIRONMENT` doesn't match the credential pair (sandbox vs. production) |
| Webhook always gets `401` | The dashboard's signature key and `NOMBA_WEBHOOK_SECRET` don't match, or you restarted the server after changing `.env` without it picking up the new value |
| Webhook never arrives | Check the tunnel is still running and the dashboard URL still points at the current tunnel domain (ngrok's free URLs change on restart) |
| A route 404s | Remember the `/v1` prefix — routes aren't mounted at the bare path |

## License

MIT
