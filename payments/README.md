# payments

A small FastAPI server for exercising the [`nomba`](https://developer.nomba.com)
Python SDK's four Accept Payment products: **virtual accounts**, **checkout**,
**direct debit**, and **payment methods** — plus receiving, verifying, and
handling the asynchronous webhooks Nomba sends back about those payments.

This is the same app structure as [`../webhooks`](../webhooks) and
[`../bills`](../bills) — same layers (router → service), same env validation,
same logger, same webhook-verification approach — applied to the
accept-payment side of the SDK. Unlike `bills` (five billers sharing one
near-identical shape, all in one module), these four products have genuinely
different shapes, so each gets its own package:

```
src/payments_example/
├── virtual_accounts/
├── checkout/
├── direct_debits/
├── payment_methods/
└── webhooks/
```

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
   | `PORT` | no | `43904` | Port the HTTP server listens on |
   | `NOMBA_ACCOUNT_ID` | yes | — | Your Nomba parent account ID |
   | `NOMBA_CLIENT_ID` | yes | — | API client ID |
   | `NOMBA_CLIENT_SECRET` | yes | — | API client secret |
   | `NOMBA_ENVIRONMENT` | no | `sandbox` | `sandbox` or `production` — must match your credentials |
   | `NOMBA_WEBHOOK_SECRET` | yes | — | The signature key configured on your webhook subscription; used to verify incoming webhooks |
   | `DATABASE_PATH` | no | `./payments_example.db` | Where the local SQLite database file is created — see [Database](#database) |

   Every variable is validated at boot (via `pydantic-settings` in
   `src/payments_example/config.py`): a missing or malformed value crashes the
   process immediately with a clear error instead of failing later, mid-request.

3. Start the server:

   ```bash
   uv run python -m payments_example.main
   ```

Note the default `PORT` (`43904`) differs from `../webhooks`'s (`43902`) and
`../bills`'s (`43903`), so you can run all three examples side by side
without a collision.

## Scripts

| Command | What it does |
| --- | --- |
| `uv run python -m payments_example.main` | Runs the server |
| `uv run pytest` | Runs the test suite |

## Database

Every virtual account, checkout order, direct-debit mandate/debit, and
tokenized card gets a row in a local SQLite database (`DATABASE_PATH`,
default `./payments_example.db`), via Python's built-in `sqlite3` — no ORM,
no build step. `src/payments_example/database.py` opens the connection and
applies `src/payments_example/schema.sql` (idempotent `CREATE TABLE IF NOT
EXISTS` statements) on every boot. Six tables, one per concern:
`virtual_accounts`, `checkout_orders`, `direct_debit_mandates`,
`direct_debit_debits` (one row per debit attempt against a mandate),
`payment_methods` (a cache of tokenized cards), and `webhook_deliveries`
(every webhook delivery, see below). Each of the first five uses the natural
key for that resource — `accountRef`, `orderReference`,
`merchantReference`/`mandateId`, `tokenKey` — plus `status` and
`request_payload`/`response_payload` as JSON.

**When rows get written:**

- `create_virtual_account`/`create_order`/`create_mandate`/`debit_mandate`
  insert a row once their SDK call resolves; `update_virtual_account`/
  `expire_virtual_account`/`cancel_order`/`update_mandate_status` update the
  matching row; `get_virtual_account`/`fetch_transaction`/
  `get_mandate_status` refresh it with whatever Nomba says now.
- `refund` is the one call with outcome hooks (see
  [Checkout refund outcomes](#checkout-refund-outcomes)) — those hooks in
  [`checkout/hooks.py`](src/payments_example/checkout/hooks.py) persist,
  keyed by `transaction_id` since a refund has no `orderReference` to go on.
- `list_tokenized_cards` upserts every card Nomba returns into
  `payment_methods`; `delete_tokenized_card` removes the matching local row too.
- `handle_webhook_event` updates a `checkout_orders` row by `transaction_id`
  when a webhook arrives — or inserts one if there wasn't a prior local row.

**Every webhook delivery is also logged**, independent of whether it matched
a checkout order, the same way as in `../webhooks` and `../bills`: a
`webhook_deliveries` row for every request — accepted or rejected — written
*before* checking the signature, marked `processed`/`failed` afterward.

## API reference

All routes are mounted under the `/v1` prefix.

### Virtual accounts

A virtual account is a dedicated account number customers pay into by bank
transfer; inflows are routed to your parent account. Static accounts (no
`expiryDate`) are for repeat payments; dynamic ones (with an `expiryDate`)
are for one-off, time-bound payments.

#### `POST /v1/virtual-accounts`

```bash
curl -X POST http://localhost:43904/v1/virtual-accounts \
  -H "Content-Type: application/json" \
  -d '{
    "accountRef": "invoice-2026-0001-ref",
    "accountName": "Daniel Scorsese",
    "expectedAmount": 20000,
    "callbackUrl": "https://merchant.example.com/v1/webhooks/nomba"
  }'
```

| Field | Type | Rule |
| --- | --- | --- |
| `accountRef` | string | required, 16–64 characters — your reference |
| `accountName` | string | required, 8–64 characters |
| `bvn` / `nin` | string | optional; `nin` is exactly 11 digits. Defaults to the parent account's BVN if neither is given |
| `expiryDate` | string | optional, `YYYY-MM-DD HH:mm:ss`. Omit for a static (permanent) account |
| `expectedAmount` | number | optional — once set, only an exact-amount inflow is accepted |
| `callbackUrl` | string | optional — receives `payment_success`/`payment_failed` for inflows to this account |
| `restrictInflowToAccountName` | boolean | optional |

The response includes `bankAccountNumber`, the number customers transfer to.

#### `GET /v1/virtual-accounts/{identifier}`

Looks up a virtual account by its `accountRef` or bank account number.

#### `PUT /v1/virtual-accounts/{identifier}`

Updates an account's reference, name, or expected amount.

#### `DELETE /v1/virtual-accounts/{identifier}`

Expires an account, so it stops accepting payments. Each business can hold
at most 2 virtual accounts at a time — expire old ones to create more.

#### `POST /v1/virtual-accounts/list`

Filters your virtual accounts. Filters go in the body; `cursor`/`limit` are
query params.

```bash
curl -X POST "http://localhost:43904/v1/virtual-accounts/list?limit=10" \
  -H "Content-Type: application/json" \
  -d '{"expired": false}'
```

### Checkout

A hosted payment page: create an order, send the customer to its
`checkoutLink`, then verify the transaction server-side once Nomba's
`payment_success` webhook arrives — **never fulfil an order from the webhook
alone.**

#### `POST /v1/checkout/orders`

```bash
curl -X POST http://localhost:43904/v1/checkout/orders \
  -H "Content-Type: application/json" \
  -d '{
    "order": {
      "orderReference": "order-2026-0001",
      "customerEmail": "customer@example.com",
      "callbackUrl": "https://merchant.example.com/checkout/callback",
      "amount": 10000,
      "currency": "NGN"
    },
    "tokenizeCard": true
  }'
```

| Field | Type | Rule |
| --- | --- | --- |
| `order.callbackUrl` | string | required — where the customer is redirected after paying |
| `order.customerEmail` | string | required |
| `order.amount` | number | required, positive |
| `order.currency` | string | required — `NGN`, `CDF`, `USD`, `EUR`, or `GBP`; DRC accounts can't use `NGN` |
| `order.orderReference` | string | optional — your idempotency key for the order |
| `order.allowedPaymentMethods` | string[] | optional |
| `order.orderMetaData` | object | optional string key-value pairs, returned in webhook payloads |
| `tokenizeCard` | boolean | optional — set to save the card used for later charges via `/v1/payment-methods` and `/v1/checkout/charge-tokenized-card` |

The response's `checkoutLink` is where you send the customer (redirect or iframe).

#### `GET /v1/checkout/transaction`

```bash
curl "http://localhost:43904/v1/checkout/transaction?idType=ORDER_REFERENCE&id=order-2026-0001"
```

Check `transactionDetails.status` (`PAYMENT SUCCESSFUL`, `PENDING`, or
`FAILED PAYMENT`) to verify payment — not the envelope's status code, which
is empty on non-card rails.

#### `POST /v1/checkout/orders/cancel`

Cancels an order that hasn't been paid yet. Use `/v1/checkout/refund` once a
payment has already gone through.

#### `POST /v1/checkout/refund`

```bash
curl -X POST http://localhost:43904/v1/checkout/refund \
  -H "Content-Type: application/json" \
  -d '{"transactionId": "TXN-123456789", "amount": 5000}'
```

| Field | Type | Rule |
| --- | --- | --- |
| `transactionId` | string | required |
| `amount` | number | optional — omit for a full refund |
| `accountNumber` / `bankCode` | string | optional — refund by bank transfer instead of back to the original payment method |

This is the only payments call in this example that goes through the SDK's
success/pending/failed outcome hooks — see
[Checkout refund outcomes](#checkout-refund-outcomes) below.

#### `POST /v1/checkout/charge-tokenized-card`

```bash
curl -X POST http://localhost:43904/v1/checkout/charge-tokenized-card \
  -H "Content-Type: application/json" \
  -d '{
    "tokenKey": "e890bd1a9f0d",
    "order": {
      "customerEmail": "customer@example.com",
      "callbackUrl": "https://merchant.example.com/checkout/callback",
      "amount": 10000,
      "currency": "NGN"
    }
  }'
```

A `code` of `"00"` does **not** mean the charge succeeded — check the
response's `status` and `otpRequired`. If `otpRequired` is `true`, the
customer's bank needs an OTP before the charge completes; submitting that
OTP is out of scope for this example (it's `client.charge.submit_card_otp`,
part of the SDK's manual card-entry flow, not the tokenized-card flow this
app covers).

### Direct debit

Mandates let you pull funds from a customer's bank account on a schedule,
with their prior authorization — useful for subscriptions and recurring
bills.

**Lifecycle:** create a mandate → the customer authenticates it with a ₦50
token payment to a NIBSS-provided account → their bank approves it (up to 72
hours) → only once a mandate is both `ACTIVE` and has advice status
`ADVICE_SENT` can it be debited.

#### `POST /v1/direct-debits`

```bash
curl -X POST http://localhost:43904/v1/direct-debits \
  -H "Content-Type: application/json" \
  -d '{
    "customerAccountNumber": "0212343456",
    "bankCode": "101",
    "customerName": "Kolapo Ojo",
    "customerAccountName": "Kolapo Ojo",
    "amount": 100,
    "frequency": "WEEKLY",
    "merchantReference": "12003074001",
    "startDate": "2026-08-29T14:58",
    "endDate": "2026-08-30T10:40",
    "customerEmail": "kolapo@example.com",
    "startImmediately": true
  }'
```

| Field | Type | Rule |
| --- | --- | --- |
| `customerAccountNumber` / `bankCode` / `customerName` / `customerAccountName` / `customerEmail` | string | required |
| `amount` | number | required, positive |
| `frequency` | string | required — `VARIABLE`, `WEEKLY`, `EVERY_TWO_WEEKS`, `MONTHLY`, or `EVERY_<N>_MONTHS` up to 12 |
| `merchantReference` | string | required — digits only, unique per mandate |
| `startDate` / `endDate` | string | required |
| `customerAddress` / `customerPhoneNumber` / `narration` / `startImmediately` | — | optional |

#### `GET /v1/direct-debits/{mandate_id}`

Checks a mandate's status (`mandateStatus` and `mandateAdviceStatus`).

#### `POST /v1/direct-debits/debit`

```bash
curl -X POST http://localhost:43904/v1/direct-debits/debit \
  -H "Content-Type: application/json" \
  -d '{"mandateId": "abc123", "amount": "110.00"}'
```

Only a mandate that is both `ACTIVE` and `ADVICE_SENT` can be debited.

#### `PUT /v1/direct-debits/status`

Suspends, activates, or deletes a mandate.

```bash
curl -X PUT http://localhost:43904/v1/direct-debits/status \
  -H "Content-Type: application/json" \
  -d '{"mandateId": "abc123", "status": "SUSPEND"}'
```

#### `GET /v1/direct-debits`

Lists mandates, paginated (`page`, `pageSize`, `from`, `to`, `status`).

### Payment methods

A local cache of tokenized (saved) cards from checkout orders created with
`tokenizeCard: true`.

#### `GET /v1/payment-methods`

Lists tokenized cards (`customerEmail`, `startDate`, `endDate`, `page` query params).

#### `PUT /v1/payment-methods`

Moves a card's association to a different customer email.

```bash
curl -X PUT http://localhost:43904/v1/payment-methods \
  -H "Content-Type: application/json" \
  -d '{"tokenKey": "e890bd1a9f0d", "currentEmailAddress": "old@example.com", "newEmailAddress": "new@example.com"}'
```

#### `DELETE /v1/payment-methods`

Deletes a tokenized card.

```bash
curl -X DELETE http://localhost:43904/v1/payment-methods \
  -H "Content-Type: application/json" \
  -d '{"tokenKey": "e890bd1a9f0d"}'
```

### `POST /v1/webhooks/nomba`

Where Nomba delivers webhook events. Not meant to be called directly — see
[Webhooks](#webhooks) below.

Every successful response is wrapped the same way, and every error is
wrapped consistently, with a status code that matches the failure (`400` for
a bad request body, `401` for a bad webhook signature, `500` for anything
unexpected) — see `../webhooks`'s README for the exact envelope shape.

## Checkout refund outcomes

`client.checkout.refund()` is the only call in this example that resolves to
one of three outcomes, handled by the `on_success`/`on_pending`/`on_failed`
hooks in
[`src/payments_example/checkout/hooks.py`](src/payments_example/checkout/hooks.py):

| Outcome | Meaning | What this app currently does |
| --- | --- | --- |
| `success` | Refund done | Logs it, persists it as `refunded` |
| `pending` | Not final — still processing, or an undocumented code | Logs and persists it as `refund_pending`; wait for the webhook or requery |
| `failed` | A definite rejection | Logs a warning, persists it as `refund_failed` |

Every other call in this example (virtual accounts, checkout besides
`refund`, direct debits, payment methods) raises `NombaError` directly on
failure instead of going through outcome hooks — none of them are
documented as idempotent-retriable the way a bank transfer or bill payment is.

## Webhooks

`POST /v1/webhooks/nomba` verifies the `nomba-signature`/`nomba-timestamp`
headers against `NOMBA_WEBHOOK_SECRET` before doing anything else, using the
SDK's `verify_signature`. An invalid signature gets a `401` and the event is
never processed. A valid one is handed to
[`src/payments_example/webhooks/service.py`](src/payments_example/webhooks/service.py),
which updates the matching `checkout_orders` row.

To receive real webhooks locally:

1. Start a tunnel: `ngrok http 43904` (or your configured `PORT`).
2. In the Nomba dashboard, under **Developer → Webhook Setup**, set the URL
   to `https://<your-tunnel-domain>/v1/webhooks/nomba`, and set the
   signature key to the same value as your `NOMBA_WEBHOOK_SECRET`.
3. Subscribe to the events you care about (`payment_success`, `payment_failed`).

## Project structure

```
src/payments_example/
├── main.py                 # entry point: inits the db, prints routes, runs uvicorn
├── app.py                  # FastAPI app: middleware + route mounting
├── config.py                # validated environment variables (pydantic-settings)
├── logger.py                 # Nest-style console logger, on top of stdlib logging
├── request_logger.py          # logs every request's method/path/status/duration
├── responses.py                # shared success/error JSON envelopes + exception handlers
├── database.py                  # opens the sqlite connection, applies schema.sql on boot
├── schema.sql                     # table definitions (six tables, see Database)
├── nomba_client.py                 # the shared, configured SDK client
├── virtual_accounts/                # /v1/virtual-accounts
├── checkout/                         # /v1/checkout (+ hooks.py for refund outcomes)
├── direct_debits/                     # /v1/direct-debits
├── payment_methods/                    # /v1/payment-methods
└── webhooks/                            # /v1/webhooks
```

Each domain follows a **router → service** split: routers only know about
the HTTP request/response, services only know about the Nomba SDK and the
database.

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| Crash on boot with a pydantic validation error | A required env var is missing — check `.env` against the table above |
| `TokenError` on any call | Wrong credentials, or `NOMBA_ENVIRONMENT` doesn't match the credential pair (sandbox vs. production) |
| Webhook always gets `401` | The dashboard's signature key and `NOMBA_WEBHOOK_SECRET` don't match, or you restarted the server after changing `.env` without it picking up the new value |
| A route 404s | Remember the `/v1` prefix — routes aren't mounted at the bare path |

## License

MIT
