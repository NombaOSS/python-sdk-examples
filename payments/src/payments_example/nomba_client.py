from nomba import Nomba

from payments_example.config import settings

client = Nomba(
    account_id=settings.nomba_account_id,
    client_id=settings.nomba_client_id,
    client_secret=settings.nomba_client_secret,
    environment=settings.nomba_environment,
)
