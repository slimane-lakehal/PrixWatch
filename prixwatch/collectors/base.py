from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prixwatch.models import PriceObservation, Product, Store
from prixwatch.models.price_observation import DataSource


@dataclass
class CollectedPrice:
    """Flat representation of one price observation from any source."""
    price: float
    # Product
    product_external_id: str
    product_name: str
    product_category: str = ""
    product_barcode: str | None = None
    product_unit: str | None = None
    # Store
    store_external_id: str = ""
    store_name: str = ""
    store_brand: str = ""
    store_city: str = ""
    store_postal_code: str = ""
    store_lat: float | None = None
    store_lng: float | None = None
    # Metadata
    observed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: DataSource = DataSource.API


class BaseCollector(ABC):
    source: str  # override in subclass

    @abstractmethod
    async def collect(self) -> list[CollectedPrice]:
        """Fetch raw prices from the source."""
        ...

    async def run(self, session: AsyncSession) -> int:
        """
        Collect prices, upsert products/stores, persist observations.
        Returns the number of observations saved.
        """
        prices = await self.collect()
        if not prices:
            return 0

        product_map = await self._upsert_products(session, prices)
        store_map = await self._upsert_stores(session, prices)

        observations = [
            PriceObservation(
                product_id=product_map[p.product_external_id],
                store_id=store_map[p.store_external_id],
                price=p.price,
                observed_at=p.observed_at,
                source=p.source,
            )
            for p in prices
            if p.product_external_id in product_map and p.store_external_id in store_map
        ]
        session.add_all(observations)
        await session.commit()
        return len(observations)

    async def _upsert_products(
        self, session: AsyncSession, prices: list[CollectedPrice]
    ) -> dict[str, int]:
        product_map: dict[str, int] = {}
        for p in prices:
            eid = p.product_external_id
            if eid in product_map:
                continue
            row = (await session.execute(
                select(Product.id).where(Product.external_id == eid)
            )).scalar_one_or_none()
            if row is None:
                obj = Product(
                    name=p.product_name,
                    category=p.product_category or None,
                    barcode=p.product_barcode,
                    unit=p.product_unit,
                    external_id=eid,
                )
                session.add(obj)
                await session.flush()
                product_map[eid] = obj.id
            else:
                product_map[eid] = row
        return product_map

    async def _upsert_stores(
        self, session: AsyncSession, prices: list[CollectedPrice]
    ) -> dict[str, int]:
        store_map: dict[str, int] = {}
        for p in prices:
            eid = p.store_external_id
            if not eid or eid in store_map:
                continue
            row = (await session.execute(
                select(Store.id).where(Store.external_id == eid)
            )).scalar_one_or_none()
            if row is None:
                obj = Store(
                    name=p.store_name,
                    brand=p.store_brand or None,
                    city=p.store_city or None,
                    postal_code=p.store_postal_code or None,
                    lat=p.store_lat,
                    lng=p.store_lng,
                    external_id=eid,
                )
                session.add(obj)
                await session.flush()
                store_map[eid] = obj.id
            else:
                store_map[eid] = row
        return store_map
