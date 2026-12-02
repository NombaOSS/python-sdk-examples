# bills

A small FastAPI server for exercising the [`nomba`](https://developer.nomba.com)
Python SDK: it looks up and pays electricity, cable TV, betting, airtime and
data bills, looks up a customer's previous bill payments, and receives,
verifies, and handles the asynchronous webhooks Nomba sends back about those
payments (success, pending, failed, etc).

This is the same app structure as [`../webhooks`](../webhooks) — same layers
(router → service), same env validation, same logger, same
webhook-verification approach — applied to the bills side of the SDK instead
of transfers. If you've read that example, everything below about *how* the
code is organized will already be familiar; this README covers what's
specific to bills.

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
   | `PORT` | no | `43903` | Port the HTTP server listens on |
   | `NOMBA_ACCOUNT_ID` | yes | — | Your Nomba parent account ID |
   | `NOMBA_CLIENT_ID` | yes | — | API client ID |
   | `NOMBA_CLIENT_SECRET` | yes | — | API client secret |
   | `NOMBA_ENVIRONMENT` | no | `sandbox` | `sandbox` or `production` — must match your credentials |
   | `NOMBA_WEBHOOK_SECRET` | yes | — | The signature key configured on your webhook subscription; used to verify incoming webhooks |
   | `DATABASE_PATH` | no | `./bills_example.db` | Where the local SQLite database file is created — see [Database](#database) |
   | `CORS_ALLOWED_ORIGINS` | no | (none) | Comma-separated list of origins allowed to call this API from a browser |

   Every variable is validated at boot (via `pydantic-settings` in
   `src/bills_example/config.py`): a missing or malformed value crashes the
   process immediately with a clear error instead of failing later, mid-request.

3. Start the server:

   ```bash
   uv run python -m bills_example.main
   ```

On boot the server prints every registered route:

```
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap] Server is running on port 43903
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap] Available routes:
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/bills/electricity/providers
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/bills/electricity/lookup-meter
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/bills/electricity
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/bills/electricity/{bill_id}
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/bills/cable/plans
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/bills/cable/lookup-customer
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/bills/cable
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/bills/betting/providers
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/bills/betting/lookup-customer
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/bills/betting
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/bills/airtime
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/bills/data/plans/{network}
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/bills/data
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/bills/customers/{customer_id}/subscriptions
[ExampleServer] 12345  - 12/02/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/webhooks/nomba
```

Note the default `PORT` (`43903`) differs from `../webhooks`'s (`43902`), so
you can run both examples side by side without a collision.

## Scripts

| Command | What it does |
| --- | --- |
| `uv run python -m bills_example.main` | Runs the server |
| `uv run pytest` | Runs the test suite |

## Database

Every bill payment gets a row in a local SQLite database (`DATABASE_PATH`,
default `./bills_example.db`), via Python's built-in `sqlite3` — no ORM, no
build step. `src/bills_example/database.py` opens the connection and applies
`src/bills_example/schema.sql` (idempotent `CREATE TABLE IF NOT EXISTS`
statements) on every boot, so `uv sync && uv run python -m
bills_example.main` works with no extra migration step. Two tables:

- `bill_payments` — shared by every biller and discriminated by a
  `biller_type` column (`electricity`/`cable`/`betting`/`airtime`/`data`).
  `reference` is the `merchantTxRef` you chose, `transaction_id` is Nomba's
  own id once known, plus `status` and `request_payload`/`response_payload`
  as JSON.
- `webhook_deliveries` — every webhook delivery, see below.

**When rows get written:**

- `pay_electricity_bill`/`pay_cable_bill`/`pay_betting_bill`/`buy_airtime`/
  `buy_data` insert a row from whichever of the three outcome hooks in
  [`bills/hooks.py`](src/bills_example/bills/hooks.py) runs — the same
  `TODO`-marked extension point mentioned under
  [Bill payment outcomes](#bill-payment-outcomes) — now persisting instead
  of only logging.
- `get_bill_details` refreshes that row with whatever the requery call returns.
- `handle_webhook_event` updates the matching `bill_payments` row (by
  `transaction_id`) when a webhook arrives, or inserts one if there wasn't a
  prior local row.

**Every webhook delivery is also logged**, independent of whether it matched
a payment: `handle_webhook` in
[`webhooks/router.py`](src/bills_example/webhooks/router.py) writes a
`webhook_deliveries` row for every request — accepted or rejected — via
`log_delivery`, *before* checking the signature, so a rejected delivery
(`signature_valid: false`, `status: 'rejected'`) still leaves a durable
record of exactly what was sent, not just a console line that's lost on
restart. Once accepted, the row is marked `status: 'processed'` after
`handle_webhook_event` runs, or `status: 'failed'` (with the error message)
if it raises.

## API reference

All routes are mounted under the `/v1` prefix. Five billers are covered —
electricity, cable TV, betting, airtime and data — plus one endpoint that
looks across all of them for a given customer.

Electricity, cable and betting share the same shape: **list providers →
look up the customer (validate before paying) → pay**. Airtime has no lookup
step — there's nothing to validate ahead of a plain phone-number top-up.
Data looks up *plans* (by network) rather than a customer, since a data
purchase targets a plan (`productId`), not an amount.

### `GET /v1/bills/electricity/providers`

Lists the electricity distribution companies (discos) available for meter
lookup and payment.

```bash
curl http://localhost:43903/v1/bills/electricity/providers
```

### `POST /v1/bills/electricity/lookup-meter`

Resolves a meter/customer ID to the customer's name. Always call this before
paying to confirm the meter is valid.

```bash
curl -X POST http://localhost:43903/v1/bills/electricity/lookup-meter \
  -H "Content-Type: application/json" \
  -d '{"disco": "ikeja-electric", "customerId": "1234567890"}'
```

| Field | Type | Rule |
| --- | --- | --- |
| `disco` | string | required — from `GET /v1/bills/electricity/providers` |
| `customerId` | string | required — the meter number |

### `POST /v1/bills/electricity`

Pays an electricity bill.

```bash
curl -X POST http://localhost:43903/v1/bills/electricity \
  -H "Content-Type: application/json" \
  -d '{
    "disco": "ikeja-electric",
    "customerId": "1234567890",
    "amount": 5000,
    "payerName": "Jane Doe",
    "meterType": "PREPAID",
    "merchantTxRef": "bill-001"
  }'
```

| Field | Type | Rule |
| --- | --- | --- |
| `disco` | string | required — from the providers list |
| `customerId` | string | required — the meter number |
| `amount` | number | positive |
| `payerName` | string | required |
| `meterType` | string | usually `PREPAID` or `POSTPAID` |
| `merchantTxRef` | string | required — your idempotency key. Reuse the same value when retrying a *pending* payment; use a new one only after a payment has definitively failed. |

The response is whatever `on_success`/`on_pending`/`on_failed` resolves to
(see [Bill payment outcomes](#bill-payment-outcomes) below). For a
successful prepaid payment, the vend token is in `data.meta.phcnToken`.

### `GET /v1/bills/electricity/{bill_id}`

Looks up a bill payment's current status by the `merchantTxRef` you gave it
at creation (there's no separate "bill ID" — this app doesn't have a list
endpoint either, since the SDK has none to back it).

```bash
curl http://localhost:43903/v1/bills/electricity/bill-001
```

### `GET /v1/bills/cable/plans`

Lists a cable TV provider's subscription plans (bouquets) and prices.

```bash
curl "http://localhost:43903/v1/bills/cable/plans?cableTvType=dstv"
```

| Query param | Type | Rule |
| --- | --- | --- |
| `cableTvType` | string | required — e.g. `dstv`, `gotv`, `startimes`, `ShowMax` |

### `POST /v1/bills/cable/lookup-customer`

Resolves a smartcard number to the customer's account name.

```bash
curl -X POST http://localhost:43903/v1/bills/cable/lookup-customer \
  -H "Content-Type: application/json" \
  -d '{"cableTvType": "dstv", "customerId": "1234567890"}'
```

### `POST /v1/bills/cable`

Pays a cable TV subscription.

```bash
curl -X POST http://localhost:43903/v1/bills/cable \
  -H "Content-Type: application/json" \
  -d '{
    "cableTvType": "dstv",
    "customerId": "1234567890",
    "amount": 10500,
    "payerName": "Jane Doe",
    "merchantTxRef": "cable-001"
  }'
```

### `GET /v1/bills/betting/providers`

Lists the supported betting providers.

```bash
curl http://localhost:43903/v1/bills/betting/providers
```

### `POST /v1/bills/betting/lookup-customer`

Resolves a betting account/customer ID to the account name.

```bash
curl -X POST http://localhost:43903/v1/bills/betting/lookup-customer \
  -H "Content-Type: application/json" \
  -d '{"bettingProvider": "bet9ja", "customerId": "1234567"}'
```

### `POST /v1/bills/betting`

Funds a betting wallet.

```bash
curl -X POST http://localhost:43903/v1/bills/betting \
  -H "Content-Type: application/json" \
  -d '{
    "bettingProvider": "bet9ja",
    "customerId": "1234567",
    "phoneNumber": "08012345678",
    "amount": 2000,
    "payerName": "Jane Doe",
    "merchantTxRef": "bet-001"
  }'
```

### `POST /v1/bills/airtime`

Tops up a phone number directly — no lookup step.

```bash
curl -X POST http://localhost:43903/v1/bills/airtime \
  -H "Content-Type: application/json" \
  -d '{
    "phoneNumber": "08012345678",
    "network": "MTN",
    "amount": 500,
    "merchantTxRef": "airtime-001"
  }'
```

| Field | Type | Rule |
| --- | --- | --- |
| `phoneNumber` | string | 11–13 characters |
| `network` | string | `MTN`, `GLO`, `AIRTEL`, or `9MOBILE` (case-insensitive) |
| `amount` | number | positive |
| `merchantTxRef` | string | required — idempotency key |
| `senderName` | string | optional |

### `GET /v1/bills/data/plans/{network}`

Lists the data bundles available for a network.

```bash
curl http://localhost:43903/v1/bills/data/plans/mtn
```

### `POST /v1/bills/data`

Buys a data bundle. Unlike the other billers, this takes a `productId` from
the plans list rather than a free-form `amount` — buying by amount directly
is deprecated on Nomba's side.

```bash
curl -X POST http://localhost:43903/v1/bills/data \
  -H "Content-Type: application/json" \
  -d '{
    "productId": "mtn1",
    "phoneNumber": "08012345678",
    "network": "MTN",
    "merchantTxRef": "data-001"
  }'
```

### `GET /v1/bills/customers/{customer_id}/subscriptions`

Looks up a customer's previous bill payments — the meter number, smartcard
number, betting account or phone number a payment went to
(`customerBillerId` on the transaction) — across electricity, cable,
betting, airtime and data alike.

```bash
curl http://localhost:43903/v1/bills/customers/1234567890/subscriptions
```

**There's no dedicated "customer history" endpoint on the SDK for this.**
[`bills/service.py`](src/bills_example/bills/service.py)'s
`get_customer_subscription_history` demonstrates the only way to get it
today: walk the parent account's transactions
(`client.transactions.iterate_parent_transactions()`) and match on
`customerBillerId` client-side, capped at a fixed number of scanned
transactions (`SCAN_LIMIT`) so one lookup can't run away paging through an
account's entire history. That cap is a real ceiling, not a nicety — a
customer whose most recent matching bill is older than the scan window
won't be found. For anything beyond a demo, keep your own index of payments
by customer (e.g. in a database written to from the webhook handler) rather
than scanning Nomba's transaction list on every lookup.

### `POST /v1/webhooks/nomba`

Where Nomba delivers webhook events. Not meant to be called directly — see
[Webhooks](#webhooks) below.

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
  "message": ["merchantTxRef Field required"],
  "error": "Bad Request"
}
```

## Bill payment outcomes

Every money-moving call the SDK makes (electricity, cable, betting, airtime,
data) resolves to exactly one of three outcomes, handled by the
`on_success`/`on_pending`/`on_failed` hooks in
[`src/bills_example/bills/hooks.py`](src/bills_example/bills/hooks.py) —
one set of hooks covering every biller, since they all share the same
result shape:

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
[`src/bills_example/webhooks/service.py`](src/bills_example/webhooks/service.py),
which updates the matching `bill_payments` row — same `TODO` situation as
the payment hooks for anything beyond that.

To receive real webhooks locally:

1. Start a tunnel: `ngrok http 43903` (or your configured `PORT`).
2. In the Nomba dashboard, under **Developer → Webhook Setup**, set the URL
   to `https://<your-tunnel-domain>/v1/webhooks/nomba`, and set the
   signature key to the same value as your `NOMBA_WEBHOOK_SECRET`.
3. Subscribe to the events you care about (`payment_success`, `payment_failed`).

Nomba retries failed/missed deliveries on its own — see `../webhooks`'s
README for a manual-resend example (`client.webhooks.repush()`), not wired
up as a route here.

## Project structure

```
src/bills_example/
├── main.py                 # entry point: inits the db, prints routes, runs uvicorn
├── app.py                  # FastAPI app: middleware + route mounting
├── config.py                # validated environment variables (pydantic-settings)
├── logger.py                 # Nest-style console logger, on top of stdlib logging
├── request_logger.py          # logs every request's method/path/status/duration
├── responses.py                # shared success/error JSON envelopes + exception handlers
├── database.py                  # opens the sqlite connection, applies schema.sql on boot
├── schema.sql                     # table definitions (bill_payments, webhook_deliveries)
├── nomba_client.py                 # the shared, configured SDK client
├── bills/
│   ├── router.py                    # /v1/bills routes (every biller)
│   ├── schemas.py                     # request body models (every biller)
│   ├── service.py                      # calls the Nomba SDK, discriminated by biller_type
│   └── hooks.py                         # shared on_success/on_pending/on_failed persistence
└── webhooks/
    ├── router.py                        # /v1/webhooks routes
    └── service.py                        # verifies/persists/dispatches webhook events
```

Each domain follows a **router → service** split: routers only know about the
HTTP request/response, services only know about the Nomba SDK and the
database.

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| Crash on boot with a pydantic validation error | A required env var is missing — check `.env` against the table above |
| `TokenError` on any `/v1/bills/*` call | Wrong credentials, or `NOMBA_ENVIRONMENT` doesn't match the credential pair (sandbox vs. production) |
| Webhook always gets `401` | The dashboard's signature key and `NOMBA_WEBHOOK_SECRET` don't match, or you restarted the server after changing `.env` without it picking up the new value |
| A route 404s | Remember the `/v1` prefix — routes aren't mounted at the bare path |

## License

MIT
