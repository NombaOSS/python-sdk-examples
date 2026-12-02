import os

os.environ.setdefault("NOMBA_ACCOUNT_ID", "test-account")
os.environ.setdefault("NOMBA_CLIENT_ID", "test-client")
os.environ.setdefault("NOMBA_CLIENT_SECRET", "test-secret")
os.environ.setdefault("NOMBA_WEBHOOK_SECRET", "test-webhook-secret")
os.environ.setdefault("DATABASE_PATH", ":memory:")
