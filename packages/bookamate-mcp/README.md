# bookamate-mcp

<!-- mcp-name: name.wagners/bookamate-mcp -->

Unofficial local MCP server for the [bookamat API](https://www.bookamat.com/dokumentation/api/v1/index.html), built on [`bookamate`](https://pypi.org/project/bookamate/). Runs over stdio with your own bookamat username and API key. Not affiliated with or endorsed by bookamat.

> **Status:** read-only tools: bookings, inventories, attachments, reports and configuration; no writes yet. Tools may change before 1.0.

See the [repository](https://github.com/danielwagn3r/bookamate) for setup.

Also available as a container image for agents that start MCP servers through Docker: `docker run -i --rm ghcr.io/danielwagn3r/bookamate-mcp:<version>` with your credentials as `-e` variables; the repository's README shows the configuration.

## Settings

The server takes its settings from environment variables:

| Variable | Default | What it is |
| --- | --- | --- |
| `BOOKAMATE_USERNAME` | required | Your bookamat username |
| `BOOKAMATE_API_KEY` | required | Your personal API key, under "Mein Account" in bookamat |
| `BOOKAMATE_SUBDOMAIN` | none | Your Subdomain, as in `https://<subdomain>.bookamat.com/`, for links into the web UI |
| `BOOKAMATE_RETRY_ATTEMPTS` | `3` | Attempts per request, the first included |
| `BOOKAMATE_RETRY_TIMEOUT` | `30` | Seconds all attempts of one request may take |
| `BOOKAMATE_CONNECT_TIMEOUT` | `5` | Seconds to wait for a connection |
| `BOOKAMATE_READ_TIMEOUT` | `30` | Seconds to wait for an answer |
