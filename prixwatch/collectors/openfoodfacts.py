"""
Open Food Facts collector.

OFF provides product catalog data (name, category, barcode) but NOT store prices.
Use this to enrich the products table; pair with a pricing source for observations.

Prices API: https://prices.openfoodfacts.org (separate service, future integration)
"""
import httpx

from prixwatch.collectors.base import BaseCollector, CollectedPrice

OFF_SEARCH_URL = "https://world.openfoodfacts.org/cgi/search.pl"
OFF_HEADERS = {"User-Agent": "PrixWatch/0.1 (price tracker; contact@example.com)"}


class OpenFoodFactsCollector(BaseCollector):
    """
    Catalog-only collector — returns no CollectedPrice (no store/price data).
    Use `search_products()` directly to populate the products table via another path.
    """
    source = "openfoodfacts"

    def __init__(self, search_terms: list[str], max_per_term: int = 50):
        self.search_terms = search_terms
        self.max_per_term = max_per_term

    async def collect(self) -> list[CollectedPrice]:
        # OFF has no store-level prices — nothing to persist as observations.
        # Override in a subclass if you integrate Open Prices.
        return []

    async def search_products(self, term: str) -> list[dict]:
        """Return raw product dicts from OFF for manual import or enrichment."""
        async with httpx.AsyncClient(timeout=30, headers=OFF_HEADERS) as client:
            resp = await client.get(
                OFF_SEARCH_URL,
                params={
                    "action": "process",
                    "json": "true",
                    "fields": "code,product_name,categories_tags,quantity,nutriments",
                    "search_terms": term,
                    "page_size": self.max_per_term,
                },
            )
            resp.raise_for_status()
            return resp.json().get("products", [])

    async def get_product_by_barcode(self, barcode: str) -> dict | None:
        """Fetch a single product by EAN barcode."""
        async with httpx.AsyncClient(timeout=15, headers=OFF_HEADERS) as client:
            resp = await client.get(
                f"https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
            )
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            data = resp.json()
            return data.get("product")
