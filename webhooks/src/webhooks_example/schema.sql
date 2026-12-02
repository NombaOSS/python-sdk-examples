-- One row per bank transfer. `reference` is the merchant_tx_ref chosen at creation;
-- `transaction_id` is Nomba's own id, filled in once known, and is what incoming
-- webhooks are matched against.
CREATE TABLE IF NOT EXISTS transfers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reference TEXT NOT NULL UNIQUE,
    transaction_id TEXT,
    session_id TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    amount REAL,
    request_payload TEXT,
    response_payload TEXT,
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
    updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

-- One row per webhook delivery, logged regardless of whether the signature was valid or it
-- matched a known transfer: an audit trail independent of `transfers`, and a hook point for a
-- future processor to read unprocessed (status = 'received') deliveries from.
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
