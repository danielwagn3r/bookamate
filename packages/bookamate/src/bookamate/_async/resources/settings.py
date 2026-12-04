"""Settings, the default configuration per Account (upstream ``user.txt``,
"Grundeinstellungen")."""

from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate.models import Setting


class Settings(ReadableResource[Setting]):
    def __init__(self, transport: Transport, prefix: str) -> None:
        super().__init__(transport, f"{prefix}user/settings/", Setting)
