# mcp-server

Read-only MCP server over the cleaned Manhattan sales table (DOF 2016-2025 joined to PLUTO).

| tool | returns |
| --- | --- |
| `cre_list_neighborhoods` | neighborhoods with record counts |
| `cre_get_sale` | one sale by BBL + date, with data quality issues |
| `cre_search_sales` | sales for a neighborhood, asset class and year (max 100) |
| `cre_comps_median` | median $/sqft of usable sales before a date, null under 5 comps |
| `cre_building` | PLUTO attributes for a lot |

Design choices:

- read-only, no file paths or free-form queries as inputs
- every input validated (BBL format, ISO dates, fixed asset classes, known neighborhoods)
- data problems are returned with the record instead of hidden, and `usable_for_ppsf` says whether a $/sqft can be quoted
- thin comps return `null` with a reason rather than a number

## Run

From the repo root:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mcp-server/server.py                        # stdio
mcp dev mcp-server/server.py                       # inspector
python -m unittest discover -s mcp-server/tests
```

On Intel Macs the latest `cryptography` (pulled in by `mcp`) has no prebuilt wheel. Install with `pip install --only-binary=cryptography -r requirements.txt` to get the newest version that has one.

Data comes from `../../nyc-cre-signal/data/interim/sales.csv` (run that pipeline first) or `CRE_SALES_CSV`.

To use it from an MCP client, register `<repo>/.venv/bin/python <repo>/mcp-server/server.py` as the command.
