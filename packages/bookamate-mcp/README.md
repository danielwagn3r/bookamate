# bookamate-mcp

<!-- mcp-name: name.wagners/bookamate-mcp -->

Unofficial local MCP server for the [bookamat API](https://www.bookamat.com/dokumentation/api/v1/index.html), built on [`bookamate`](https://pypi.org/project/bookamate/). Runs over stdio with your own bookamat username and API key. Not affiliated with or endorsed by bookamat.

> **Status:** read-only tools: bookings, inventories, attachments, reports and configuration; no writes yet. Tools may change before 1.0.

See the [repository](https://github.com/danielwagn3r/bookamate) for setup.

Also available as a container image for agents that start MCP servers through Docker: `docker run -i --rm ghcr.io/danielwagn3r/bookamate-mcp:<version>` with your credentials as `-e` variables; the repository's README shows the configuration.
