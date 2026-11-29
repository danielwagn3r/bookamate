"""Configuration shared by the async and sync clients."""

DEFAULT_BASE_URL = "https://www.bookamat.com/api/v1/"
"""The API root. Resource URLs add ``<country>/<year>/`` and the resource path."""

ENV_USERNAME = "BOOKAMATE_USERNAME"
ENV_API_KEY = "BOOKAMATE_API_KEY"
ENV_BASE_URL = "BOOKAMATE_BASE_URL"
ENV_ACCOUNT = "BOOKAMATE_ACCOUNT"
