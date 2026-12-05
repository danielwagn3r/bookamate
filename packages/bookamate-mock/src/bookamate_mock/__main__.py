"""``uv run bookamate-mock``: serve the mock for manual trials."""

import argparse
import sys

import uvicorn

from bookamate_mock.app import API_PREFIX, create_app


def main() -> None:
    """Entry point of ``bookamate-mock``."""
    parser = argparse.ArgumentParser(description="Serve a local mock of the bookamat API.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    host: str = args.host
    port: int = args.port
    base_url = f"http://{host}:{port}{API_PREFIX}/"
    print(f"bookamate-mock: set BOOKAMATE_BASE_URL={base_url}", file=sys.stderr)  # noqa: T201
    uvicorn.run(create_app(), host=host, port=port)


if __name__ == "__main__":
    main()
