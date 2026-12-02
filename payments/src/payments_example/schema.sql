-- `reference` is the accountRef chosen at creation.
CREATE TABLE IF NOT EXISTS virtual_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'active',
    request_payload TEXT,
    response_payload TEXT,
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
    updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

-- `reference` is the orderReference we chose (or, if none was given, the one Nomba generated
-- in its create_order response). `transaction_id` is filled in once payment completes -- the
-- field incoming webhooks and checkout.refund are matched against.
CREATE TABLE IF NOT EXISTS checkout_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    transaction_id TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    amount REAL,
    request_payload TEXT,
    response_payload TEXT,
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
    updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

-- `reference` is the merchant_reference chosen at creation; `mandate_id` is Nomba's own id,
-- needed for every subsequent call (get_mandate_status/debit_mandate/update_mandate_status).
CREATE TABLE IF NOT EXISTS direct_debit_mandates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    mandate_id TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    amount REAL,
    request_payload TEXT,
    response_payload TEXT,
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
    updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

-- One row per debit attempt against a mandate (a mandate can be debited many times).
CREATE TABLE IF NOT EXISTS direct_debit_debits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mandate_id TEXT NOT NULL,
    -- Decimal string, as the API itself takes/returns it (e.g. "110.00") -- kept as text to
    -- avoid precision loss.
    amount TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    response_payload TEXT,
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

-- A local cache of tokenized (saved) cards, refreshed whenever list_tokenized_cards is called.
CREATE TABLE IF NOT EXISTS payment_methods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_key TEXT NOT NULL UNIQUE,
    customer_email TEXT,
    response_payload TEXT,
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
    updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

-- One row per webhook delivery, logged regardless of whether the signature was valid or it
-- matched a known checkout order -- an audit trail independent of `checkout_orders`, and a
-- hook point for a future processor to read unprocessed (status = 'received') deliveries from.
--
-- status: received (logged, not yet handled) -> processed (handled without error) or
-- failed (handler raised); rejected (signature was invalid, never handled).
CREATE TABLE IF NOT EXISTS webhook_deliveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT,
    transaction_id TEXT,
    signature_valid INTEGER NOT NULL,
    payload TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'received',
    error TEXT,
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);
