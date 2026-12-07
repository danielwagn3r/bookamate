"""Smoke-test an MCP server command over stdio against bookamate-mock (#105).

Starts ``bookamate-mock`` on a free local port and runs the command with
``BOOKAMATE_BASE_URL``, ``BOOKAMATE_USERNAME`` and ``BOOKAMATE_API_KEY`` pointing at it
(mock credentials; never a real account). Over stdio it checks that the server
initializes, lists exactly the tools of this workspace's ``bookamate-mcp``, and answers
``list_user_accounts`` from the mock with the same data as that server does in process.
``release.yml`` runs it against the container image before anything is published;
``docker run -e NAME`` passes the variables on.

Needs the workspace (the mock, the MCP SDK and ``bookamate-mcp`` for the expected tools).

Usage, as one command line:
    uv run python scripts/smoke_mcp.py -- docker run -i --rm --network host
        -e BOOKAMATE_BASE_URL -e BOOKAMATE_USERNAME -e BOOKAMATE_API_KEY bookamate-mcp:test
"""

import argparse
import os
import sys
from typing import Any

import anyio
from bookamate_mcp.server import mcp
from bookamate_mock.server import MockServer
from mcp import Client, ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MOCK_CREDENTIALS = {"BOOKAMATE_USERNAME": "dev", "BOOKAMATE_API_KEY": "dummy"}


class SmokeError(Exception):
    """What the server did wrong."""


async def tools_and_accounts(session: ClientSession | Client) -> tuple[list[str], Any]:
    """The server's tool names, and what ``list_user_accounts`` answers as data."""
    tools = sorted(tool.name for tool in (await session.list_tools()).tools)
    result = await session.call_tool("list_user_accounts", {})
    content: dict[str, Any] = result.structured_content or {}
    if result.is_error or "data" not in content:
        raise SmokeError(f"list_user_accounts answered with an error: {result.content}")
    return tools, content["data"]


async def smoke(command: list[str]) -> list[str]:
    """Check ``command`` against this workspace's server, in process; return what passed."""
    async with Client(mcp) as client:
        expected_tools, expected_data = await tools_and_accounts(client)
    params = StdioServerParameters(command=command[0], args=command[1:], env=dict(os.environ))
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        info = await session.initialize()
        passed = [f"initialized: {info.server_info.name} {info.server_info.version}"]
        tools, data = await tools_and_accounts(session)
    if tools != expected_tools:
        raise SmokeError(f"tools {tools}, expected this workspace's {expected_tools}")
    passed.append(f"{len(tools)} tools, as in this workspace")
    if data != expected_data:
        raise SmokeError(f"list_user_accounts answered {data}, this workspace {expected_data}")
    passed.append("list_user_accounts: the mock's accounts, as this workspace answers them")
    return passed


def main() -> int:
    """Print what passed, or return 1 and say what failed."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--timeout", type=float, default=120, help="seconds for all checks")
    parser.add_argument("command", nargs="+", help="the server command, after --")
    args = parser.parse_args()
    command: list[str] = args.command
    timeout: float = args.timeout

    async def run() -> list[str]:
        with anyio.fail_after(timeout):
            return await smoke(command)

    saved = dict(os.environ)
    with MockServer() as mock:
        # For both servers, the command and the one in process; restored afterwards.
        os.environ.update({"BOOKAMATE_BASE_URL": mock.base_url, **MOCK_CREDENTIALS})
        try:
            passed = anyio.run(run)
        except TimeoutError:
            failure = f"no complete answer within {timeout:g} s"
        except SmokeError as error:
            failure = str(error)
        except Exception as error:  # the server's failure, however it shows
            failure = f"{type(error).__name__}: {error}"
        else:
            print("\n".join(passed))
            return 0
        finally:
            os.environ.clear()
            os.environ.update(saved)
    print(f"Smoke test failed for {' '.join(command)}: {failure}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
