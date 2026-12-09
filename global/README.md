![global](assets/banner.svg)

# global

A small FastAPI server for exercising the [`nomba`](https://developer.nomba.com)
Python SDK's **Global Collections** (DRC mobile-money inflows) and **Global
Payout** (multi-currency wallets, FX rates, cross-border transfer and
exchange) products — plus receiving, verifying, and handling the
asynchronous webhooks Nomba sends back about payout settlement.

This is the same app structure as [`../webhooks`](../webhooks),
[`../bills`](../bills), and [`../payments`](../payments) — same layers
(router → service), same env validation, same logger, same
webhook-verification approach — applied to the global/cross-border side of
the SDK. Like `payments`, these two products have genuinely different
shapes, so each gets its own package:

```
src/global_example/
├── collections/
├── payout/
└── webhooks/
```

## Requirements

- **Python 3.12+** and [uv](https://docs.astral.sh/uv/).
- A **Nomba sandbox account** with API credentials (account ID, client ID,
  client secret, and a webhook signature key), with Global Collections/Global
  Payout access enabled.
- A **public URL** if you want Nomba to actually deliver webhooks or
  collection callbacks to this server (e.g. [ngrok](https://ngrok.com) or
  [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/))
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
   | `PORT` | no | `43905` | Port the HTTP server listens on |
   | `NOMBA_ACCOUNT_ID` | yes | — | Your Nomba parent account ID |
   | `NOMBA_CLIENT_ID` | yes | — | API client ID |
   | `NOMBA_CLIENT_SECRET` | yes | — | API client secret |
   | `NOMBA_ENVIRONMENT` | no | `sandbox` | `sandbox` or `production` — must match your credentials |
   | `NOMBA_WEBHOOK_SECRET` | yes | — | The signature key configured on your webhook subscription; used to verify incoming `/v1/webhooks/nomba` deliveries |
   | `DATABASE_PATH` | no | `./global_example.db` | Where the local SQLite database file is created — see [Database](#database) |

   Every variable is validated at boot (via `pydantic-settings` in
   `src/global_example/config.py`): a missing or malformed value crashes the
   process immediately with a clear error instead of failing later, mid-request.

3. Start the server:

   ```bash
   uv run python -m global_example.main
   ```

On boot the server prints every registered route:

```
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap] Server is running on port 43905
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap] Available routes:
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-collections/providers
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/global-collections/inflows
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-collections/transactions/{transaction_id}
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-payout/accounts
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-payout/accounts/{account_id}
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-payout/sandbox/accounts
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-payout/sandbox/accounts/{account_id}
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-payout/exchange-rates
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/global-payout/convert
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-payout/institution-providers
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-payout/payment-methods
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/global-payout/transfer
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/global-payout/exchange
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   GET /v1/global-payout/transactions/{transaction_id}
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/webhooks/nomba
[ExampleServer] 12345  - 11/26/2026, 12:00:00 PM     LOG [Bootstrap]   POST /v1/webhooks/global-collections
```

Note the default `PORT` (`43905`) differs from the other three examples'
(`43902`/`43903`/`43904`), so you can run all four side by side without a
collision.

## Scripts

| Command | What it does |
| --- | --- |
| `uv run python -m global_example.main` | Runs the server |
| `uv run pytest` | Runs the test suite |

## Database

Every inflow and payout gets a row in a local SQLite database
(`DATABASE_PATH`, default `./global_example.db`), via Python's built-in
`sqlite3` — no ORM, no build step. `src/global_example/database.py` opens
the connection and applies `src/global_example/schema.sql` (idempotent
`CREATE TABLE IF NOT EXISTS` statements) on every boot. Three tables:

- `inflows` — `reference` is Nomba's own `transactionReference` from
  `initiate_inflow`'s result, since the SDK dedupes on an `idempotencyKey`
  that isn't echoed back in the response.
- `payouts` — shared by transfers and exchanges, discriminated by a `type`
  column. `reference` is the `idempotencyKey` chosen by the caller;
  `transaction_id` is Nomba's own `wtTransactionId`, filled in once known
  (absent on a pending result). `status` is always one of the SDK's own
  `PayoutStatus` values (`PROCESSING`/`COMPLETED`/`FAILED`/`PENDING`), plus
  `REFUNDED` for a `payout_refund` webhook — every write path (hooks,
  `get_payout_transaction`, the webhook) uses this one vocabulary.
- `webhook_deliveries` — every webhook delivery, see below.

**When rows get written:**

- `initiate_inflow` inserts an `inflows` row once the SDK call resolves (it
  always comes back pending — see [below](#global-collections) — so there's
  no outcome-hook split to persist from).
- `authorize_transfer`/`authorize_exchange` insert/update a `payouts` row
  from whichever of the three outcome hooks in
  [`payout/hooks.py`](src/global_example/payout/hooks.py) runs.
- `get_inflow_transaction`/`get_payout_transaction` refresh the matching row
  with whatever Nomba says now.
- `handle_webhook_event` updates a `payouts` row by `transaction_id` when a
  `payout_success`/`payout_refund` webhook arrives. Unlike bank
  transfers/bills, a payout webhook carries no merchant-chosen reference, so
  there's nothing to insert by if no row exists yet.

**Every webhook delivery is also logged**, independent of whether it matched
a payout — same pattern as the other three examples: a `webhook_deliveries`
row for every request, written *before* checking the signature, marked
`processed`/`failed` afterward.

## API reference

All routes are mounted under the `/v1` prefix.

### Global Collections

DRC mobile-money inflows: a customer approves a charge on their phone.

#### `GET /v1/global-collections/providers`

Lists the mobile money providers available for DRC inflows.

#### `POST /v1/global-collections/inflows`

Prompts the customer to approve the charge on their phone.

```bash
curl -X POST http://localhost:43905/v1/global-collections/inflows \
  -H "Content-Type: application/json" \
  -d '{
    "phoneNumber": "+243810000000",
    "callbackUrl": "https://merchant.example.com/v1/webhooks/global-collections",
    "amount": 5000,
    "currency": "CDF",
    "topupVendor": "VODACOM",
    "idempotencyKey": "inflow-001"
  }'
```

| Field | Type | Rule |
| --- | --- | --- |
| `phoneNumber` | string | required — the customer's mobile money number |
| `callbackUrl` | string | required — where Nomba POSTs when the status changes; see [Webhooks](#webhooks) |
| `amount` | number | required, positive |
| `currency` | string | required, ISO 4217, e.g. `CDF` |
| `topupVendor` | string | required — a `code` from the providers list |
| `idempotencyKey` | string | required — the SDK never generates one for you, to prevent double collection |

This call always resolves to a pending prompt (it never settles
success/failed immediately) — poll `GET .../transactions/{id}` or wait for
the callback to learn the outcome.

#### `GET /v1/global-collections/transactions/{transaction_id}`

Looks up an inflow by the `transactionReference` from `initiate_inflow`'s response.

### Global Payout

Multi-currency wallets, FX rates, and cross-border transfer/exchange.

#### `GET /v1/global-payout/accounts`

Every currency wallet, with its balance.

#### `GET /v1/global-payout/accounts/{account_id}`

A wallet's details and balance.

#### `GET /v1/global-payout/sandbox/accounts` / `GET /v1/global-payout/sandbox/accounts/{account_id}`

Canned test wallet data — any id is echoed back for the single-account form.

#### `GET /v1/global-payout/exchange-rates`

```bash
curl "http://localhost:43905/v1/global-payout/exchange-rates?from=USD&to=CDF"
```

| Query param | Type | Rule |
| --- | --- | --- |
| `from` / `to` | string | required, ISO 4217 |
| `region` | string | optional |

#### `POST /v1/global-payout/convert`

A calculation only — no money moves.

```bash
curl -X POST http://localhost:43905/v1/global-payout/convert \
  -H "Content-Type: application/json" \
  -d '{"amount": 100, "currency": "USD", "destinationCurrency": "CDF", "transactionType": "EXCHANGE"}'
```

#### `GET /v1/global-payout/institution-providers`

The receiving institutions available for payout, optionally filtered by
`isMobileMoney` and/or `countryIsoCode`.

#### `GET /v1/global-payout/payment-methods`

The payment methods available for payout, optionally filtered by
`destinationCountryIsoCode`, `destinationCurrency`, `code`, or `name`.

#### `POST /v1/global-payout/transfer`

Sends money cross-border.

```bash
curl -X POST http://localhost:43905/v1/global-payout/transfer \
  -H "Content-Type: application/json" \
  -d '{
    "idempotencyKey": "payout-001",
    "amount": 100,
    "sourceCurrency": "USD",
    "destinationCurrency": "CDF",
    "receiverName": "Jane Doe",
    "sourceCountryIsoCode": "US",
    "destinationCountryIsoCode": "CD",
    "paymentMethod": "MobileMoney",
    "accountType": "INDIVIDUAL",
    "accountNumber": "+243810000000"
  }'
```

| Field | Type | Rule |
| --- | --- | --- |
| `idempotencyKey` | string | required — the SDK never generates one for you, to prevent double disbursement |
| `amount` | number | required, positive |
| `sourceCurrency` / `destinationCurrency` | string | required, ISO 4217 |
| `receiverName` | string | required |
| `sourceCountryIsoCode` / `destinationCountryIsoCode` | string | required, ISO 3166-1 alpha-2 |
| `paymentMethod` | string | required — `BANK`, `MobileMoney`, `INTERAC`, `FASTER_PAYMENTS`, `SEPA`, `ACH`, or `WIRE` |
| `accountType` | string | required — `INDIVIDUAL` or `CORPORATE` |
| everything else | — | optional; which fields are actually required depends on the payment method and corridor — see `payment-methods` |

The response is whatever `on_success`/`on_pending`/`on_failed` resolves to
(see [Payout outcomes](#payout-outcomes) below).

#### `POST /v1/global-payout/exchange`

Moves money between your own wallets in different currencies.

```bash
curl -X POST http://localhost:43905/v1/global-payout/exchange \
  -H "Content-Type: application/json" \
  -d '{
    "idempotencyKey": "exchange-001",
    "amount": 100,
    "sourceCurrency": "USD",
    "destinationCurrency": "CDF",
    "senderName": "Acme Inc",
    "receiverName": "Acme Inc",
    "sourceCountryIsoCode": "US",
    "destinationCountryIsoCode": "CD"
  }'
```

#### `GET /v1/global-payout/transactions/{transaction_id}`

Looks up a payout by its `wtTransactionId`.

### `POST /v1/webhooks/nomba`

Where Nomba delivers payout webhook events. Not meant to be called directly
— see [Webhooks](#webhooks) below.

### `POST /v1/webhooks/global-collections`

Where `initiate_inflow`'s per-call `callbackUrl` is pointed. Not meant to be
called directly — see [Webhooks](#webhooks) below.

Every successful response is wrapped the same way, and every error is
wrapped consistently, with a status code that matches the failure (`400`
for a bad request body, `401` for a bad webhook signature, `500` for
anything unexpected) — see `../webhooks`'s README for the exact envelope shape.

## Payout outcomes

Every money-moving call the SDK makes (`authorize_transfer`,
`authorize_exchange`) resolves to exactly one of three outcomes, handled by
the `on_success`/`on_pending`/`on_failed` hooks in
[`src/global_example/payout/hooks.py`](src/global_example/payout/hooks.py):

| Outcome | Meaning | What this app currently does |
| --- | --- | --- |
| `success` | Done (`COMPLETED`) | Logs it, persists it, and returns the result |
| `pending` | Not final — `PROCESSING`/`PENDING`, or an undocumented code. `FAILED` is treated as pending too, since the docs never confirm it's final | Logs and persists it as `PENDING`; wait for the webhook or requery |
| `failed` | A definite rejection (only a 4xx-class error) | Logs a warning and persists it as `FAILED` |

`initiate_inflow` (Global Collections) does not go through outcome hooks at
all — it never calls `settle()` on the SDK side, since it only prompts an
approval and always comes back pending.

## Webhooks

`POST /v1/webhooks/nomba` verifies the `nomba-signature`/`nomba-timestamp`
headers against `NOMBA_WEBHOOK_SECRET` before doing anything else, using the
SDK's `verify_signature`. An invalid signature gets a `401` and the event is
never processed. A valid one is handed to
[`src/global_example/webhooks/service.py`](src/global_example/webhooks/service.py),
which updates the matching `payouts` row.

`POST /v1/webhooks/global-collections` is different: it's `initiate_inflow`'s
own per-call `callbackUrl`, not the shared, signature-verified webhook
subscription. The SDK documents no signature scheme for it, so **this body is
untrusted** — anyone who can reach this route and knows/guesses a
`transactionReference` could otherwise flip that inflow's status with one
POST. The handler therefore only pulls a reference out of the body as a
*trigger*; the status/payload actually stored comes from requerying Nomba
directly (`get_inflow_transaction`, an authenticated call), never from the
callback body itself.

To receive real webhooks/callbacks locally:

1. Start a tunnel: `ngrok http 43905` (or your configured `PORT`).
2. In the Nomba dashboard, under **Developer → Webhook Setup**, set the URL
   to `https://<your-tunnel-domain>/v1/webhooks/nomba`, and set the
   signature key to the same value as your `NOMBA_WEBHOOK_SECRET`. Subscribe
   to `payout_success`/`payout_refund`.
3. For collections, pass `https://<your-tunnel-domain>/v1/webhooks/global-collections`
   as the `callbackUrl` on each `initiate_inflow` call.

## Project structure

```
src/global_example/
├── main.py                 # entry point: inits the db, prints routes, runs uvicorn
├── app.py                  # FastAPI app: middleware + route mounting
├── config.py                # validated environment variables (pydantic-settings)
├── logger.py                 # Nest-style console logger, on top of stdlib logging
├── request_logger.py          # logs every request's method/path/status/duration
├── responses.py                # shared success/error JSON envelopes + exception handlers
├── database.py                  # opens the sqlite connection, applies schema.sql on boot
├── schema.sql                     # table definitions (inflows, payouts, webhook_deliveries)
├── nomba_client.py                 # the shared, configured SDK client
├── collections/                     # /v1/global-collections
├── payout/                           # /v1/global-payout (+ hooks.py for outcome persistence)
└── webhooks/                          # /v1/webhooks/nomba + /v1/webhooks/global-collections
```

Each domain follows a **router → service** split: routers only know about
the HTTP request/response, services only know about the Nomba SDK and the
database.

## Logging

Console output is formatted to look like NestJS's default logger (colored
level, pid, timestamp, `[Context]` tag) via the small, dependency-free
`get_logger` helper in
[`src/global_example/logger.py`](src/global_example/logger.py), built on
stdlib `logging` — no logging framework dependency.

Two more things get logged automatically:

- **Every request's timing**, via
  [`src/global_example/request_logger.py`](src/global_example/request_logger.py),
  mounted as middleware ahead of every route including the webhook/callback
  ones: `METHOD path statusCode durationMs` once the response finishes.
- **The raw webhook/callback payload**, logged by both handlers in
  [`src/global_example/webhooks/router.py`](src/global_example/webhooks/router.py)
  before any processing (signature check included), so a rejected or
  malformed delivery still leaves a record of what was sent.

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| Crash on boot with a pydantic validation error | A required env var is missing — check `.env` against the table above |
| `TokenError` on any call | Wrong credentials, or `NOMBA_ENVIRONMENT` doesn't match the credential pair (sandbox vs. production), or Global Collections/Global Payout isn't enabled on the account |
| Webhook always gets `401` | The dashboard's signature key and `NOMBA_WEBHOOK_SECRET` don't match, or you restarted the server after changing `.env` without it picking up the new value |
| A route 404s | Remember the `/v1` prefix — routes aren't mounted at the bare path |

## License

MIT
