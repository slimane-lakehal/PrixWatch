"""
Collector for the official French fuel prices API.
Source: https://data.economie.gouv.fr — prix-des-carburants-en-france-flux-instantane-v2
Updates: near real-time (stations update when they change prices).
"""
from datetime import datetime, timezone
from typing import Any
import httpx
import json
import logging

from prixwatch.collectors.base import BaseCollector, CollectedPrice
from prixwatch.models.price_observation import DataSource

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

API_URL = (
    "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets"
    "/prix-des-carburants-en-france-flux-instantane-v2/records"
)

# Maps API fuel code → (human name, category)
FUEL_PRODUCTS: dict[str, tuple[str, str]] = {
    "SP95":   ("SP95 — Sans Plomb 95", "carburant"),
    "SP98":   ("SP98 — Sans Plomb 98", "carburant"),
    "E10":    ("E10 — Sans Plomb 10%", "carburant"),
    "E85":    ("E85 — Bioéthanol",     "carburant"),
    "Gazole": ("Gazole",               "carburant"),
    "GPLc":   ("GPL carburant",        "carburant"),
}


class FuelCollector(BaseCollector):
    source = "fuel_api"

    def __init__(self, max_stations: int = 5_000):
        self.max_stations = max_stations

    async def collect(self) -> list[CollectedPrice]:
        results: list[CollectedPrice] = []
        offset = 0
        page_size = 100  # API max

        async with httpx.AsyncClient(timeout=30) as client:
            while offset < self.max_stations:
                resp = await client.get(
                    API_URL,
                    params={"limit": page_size, "offset": offset},
                )
                resp.raise_for_status()
                data = json.loads(resp.text)

                records = data.get("results", [])

                if not records:
                    break

                for record in records:
                    results.extend(self._parse_record(record))
                logger.info(f"records created successfully")
                offset += len(records)
                if offset >= data.get("total_count", 0):
                    break
        logger.info(f"Collected {len(results)} prices.")
        return results

    def _parse_record(self, record: dict[str, Any]) -> list[CollectedPrice]:
        station_id = str(record.get("id", "")).strip()
        if not station_id:
            return []

        store_kwargs = dict(
            store_external_id=f"fuel_{station_id}",
            store_name=record.get("nom") or f"Station {station_id}",
            store_brand=record.get("marque") or record.get("enseignes") or "",
            store_city=record.get("ville") or "",
            store_postal_code=str(record.get("cp") or ""),
            store_lat=record.get("geom", {}).get("lat"),
            store_lng=record.get("geom", {}).get("lon")
        )

        prices: list[CollectedPrice] = []
        
        raw_prix = record.get("prix")

        if not raw_prix:
            return prices

        if isinstance(raw_prix, str):
            raw_prix = json.loads(raw_prix)

        if not isinstance(raw_prix, list):
            raw_prix = [raw_prix]

        for fuel in raw_prix:
            nom = fuel.get("@nom") or fuel.get("nom") or ""
            if nom not in FUEL_PRODUCTS:
                continue

            raw_price = fuel.get("@valeur") or fuel.get("valeur")
            if raw_price is None:
                continue
            try:
                price = float(str(raw_price).replace(",", "."))
            except ValueError:
                continue

            observed_at = datetime.now(timezone.utc)
            raw_date = fuel.get("@maj") or fuel.get("maj")
            if raw_date:
                try:
                    observed_at = datetime.fromisoformat(
                        raw_date.replace("Z", "+00:00")
                    )
                except ValueError:
                    pass

            product_name, category = FUEL_PRODUCTS[nom]
            prices.append(CollectedPrice(
                price=price,
                product_external_id=f"fuel_{nom}",
                product_name=product_name,
                product_category=category,
                product_unit="L",
                source=DataSource.API,
                observed_at=observed_at,
                **store_kwargs,
            ))

        return prices


if __name__ == "__main__":
    import asyncio
    from prixwatch.core.database import AsyncSessionLocal

    async def main():
        async with AsyncSessionLocal() as session:
            n = await FuelCollector().run(session=session)
            print(f"Collected {n} prices.")
            

    asyncio.run(main())