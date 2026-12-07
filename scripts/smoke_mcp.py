"""Smoke-test an MCP server command over stdio: it starts and lists this workspace's tools.

Runs the command as an MCP client would and checks that the server initializes and
lists exactly the tools of this workspace's ``bookamate-mcp``, in process (#105). No
tool is called, so no credentials and no network are needed: ``release.yml`` runs it
against the container image with ``--network none`` before anything is published.
Calls against bookamat are the server's own tests' job, against ``bookamate-mock``.

Needs the workspace (the MCP SDK and ``bookamate-mcp`` for the expected tools).

Usage:
    uv run python scripts/smoke_mcp.py -- docker run -i --rm --network none bookamate-mcp:test
"""

import argparse
import sys

import anyio
from bookamate_mcp.server import mcp
from mcp import Client, ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class SmokeError(Exception):
    """What the server did wrong."""


async def tool_names(session: ClientSession | Client) -> list[str]:
    """The names of the tools the server lists, sorted."""
    return sorted(tool.name for tool in (await session.list_tools()).tools)


async def smoke(command: list[str]) -> list[str]:
    """Check ``command`` against this workspace's server; return what passed."""
    async with Client(mcp) as client:
        expected = await tool_names(client)
    params = StdioServerParameters(command=command[0], args=command[1:])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        info = await session.initialize()
        tools = await tool_names(session)
    if tools != expected:
        raise SmokeError(f"tools {tools}, expected this workspace's {expected}")
    return [
        f"initialized: {' '.join(filter(None, (info.server_info.name, info.server_info.version)))}",
        f"{len(tools)} tools, as in this workspace",
    ]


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
    print(f"Smoke test failed for {' '.join(command)}: {failure}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
