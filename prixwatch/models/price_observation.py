from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from prixwatch.models.base import Base

if TYPE_CHECKING:
    from prixwatch.models.product import Product
    from prixwatch.models.store import Store


class DataSource(StrEnum):
    API = "api"
    SCRAPER = "scraper"
    MANUAL = "manual"


class PriceObservation(Base):
    __tablename__ = "price_observations"

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"), index=True)
    price: Mapped[float] = mapped_column(Numeric(10, 3))
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        index=True,
    )
    source: Mapped[DataSource] = mapped_column(String(20), default=DataSource.API)

    product: Mapped[Product] = relationship(back_populates="observations")
    store: Mapped[Store] = relationship(back_populates="observations")
