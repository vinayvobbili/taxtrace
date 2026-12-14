# Installing the taxtrace MCP server (for AI agents such as Cline)

taxtrace is a local, read-only MCP server over stdio. It reads a tax folder on this computer and returns masked text
only. It needs no API key and no account.

1. Check that [uv](https://docs.astral.sh/uv/) is installed: `uv --version`. If it isn't, install it as its
   documentation says.
2. Add this server to the MCP settings file, keeping the servers already there. Edit the file once, in place; don't
   write a new settings file in the current folder. Where it is:
   - Cline CLI: `~/.cline/data/settings/cline_mcp_settings.json` (create it if it doesn't exist).
   - Cline in VS Code: the MCP Servers button, then "Configure MCP Servers", which opens the file.

```json
{
  "mcpServers": {
    "taxtrace": {
      "command": "uvx",
      "args": ["--with", "mcp>=2.2", "--from", "taxtrace", "taxtrace", "mcp"]
    }
  }
}
```

3. The tax folder is `~/TaxData`. If the person keeps it elsewhere, ask where and add
   `"env": {"TAXTRACE_HOME": "/full/path/to/the/folder"}` to the server.
4. Check it: call the `get_status` tool of the `taxtrace` server. It answers with counts of tax years, folders and
   documents (zeros for an empty or missing folder). If the tool isn't listed yet, say so and ask the person to
   restart Cline; don't write the settings again.

Don't open, create or move anything in the tax folder while installing.
