"""Settings, the default configuration per Account (upstream ``user.txt``)."""

from bookamate._async._resource import ReadableResource
from bookamate._async._transport import Transport
from bookamate._web import AccountPaths, ListPage
from bookamate.models import Setting


class Settings(ReadableResource[Setting], ListPage):
    """The Account's Settings (Grundeinstellungen); in the web UI under Einstellungen."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        super().__init__(transport, paths.api_path("user/settings/"), Setting)
        ListPage.__init__(self, paths, "einstellungen/grundeinstellungen/")
