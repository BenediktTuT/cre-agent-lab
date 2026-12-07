"""MCP server over Manhattan sales. Read-only, stdio."""
from mcp.server import MCPServer

import queries

mcp = MCPServer("nyc-cre")


def _safe(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except queries.QueryError as e:
        return {"error": str(e)}


@mcp.tool()
def cre_list_neighborhoods() -> list[dict]:
    """Manhattan neighborhoods in the sales data with record counts."""
    return _safe(queries.list_neighborhoods)


@mcp.tool()
def cre_get_sale(bbl: str, date: str) -> dict:
    """One sale by BBL (10 digits) and date (YYYY-MM-DD), with data quality issues if any.
    Don't quote a $/sqft when usable_for_ppsf is false."""
    return _safe(queries.get_sale, bbl, date)


@mcp.tool()
def cre_search_sales(neighborhood: str, asset_class: str, year: int, market_only: bool = True,
                     limit: int = 20) -> dict:
    """Sales in a neighborhood and asset class for one year. asset_class: office, retail, hotel,
    industrial, multifamily, small_residential, condo_coop, other. Max 100 rows."""
    return _safe(queries.search_sales, neighborhood, asset_class, year, market_only, limit)


@mcp.tool()
def cre_comps_median(neighborhood: str, asset_class: str, as_of: str, months: int = 12) -> dict:
    """Median $/sqft of usable sales in the window before as_of. Returns median_ppsf null with a
    reason when there are fewer than 5 comps."""
    return _safe(queries.comps_median, neighborhood, asset_class, as_of, months)


@mcp.tool()
def cre_building(bbl: str) -> dict:
    """PLUTO attributes for a lot: building class, floors, areas, year built/altered."""
    return _safe(queries.building, bbl)


if __name__ == "__main__":
    mcp.run()
