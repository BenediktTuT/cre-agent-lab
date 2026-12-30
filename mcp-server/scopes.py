"""Which tools a client gets. Set by whoever starts the server, a client can't change it."""
import os

SCOPES = {
    "market": ["cre_list_neighborhoods", "cre_comps_median"],               # aggregates
    "records": ["cre_get_sale", "cre_search_sales", "cre_building"],        # single sales and lots
    "docs": ["cre_docs_search"],                                            # how the data was made
}


def granted(value: str | None = None) -> list[str]:
    """Tool names for a comma-separated scope list. No setting means all of them, an empty one means none."""
    if value is None:
        value = os.environ.get("CRE_SCOPES", ",".join(SCOPES))
    names = [s.strip().lower() for s in value.split(",") if s.strip()]
    unknown = sorted(set(names) - set(SCOPES))
    if unknown:   # a typo must not quietly hand out more or less than intended
        raise SystemExit(f"unknown scope {', '.join(unknown)}, use {', '.join(SCOPES)}")
    return [tool for s in SCOPES if s in names for tool in SCOPES[s]]
