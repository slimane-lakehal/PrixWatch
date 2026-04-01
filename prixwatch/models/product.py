from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from prixwatch.models.base import Base

if TYPE_CHECKING:
    from prixwatch.models.price_observation import PriceObservation


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(String(100))
    barcode: Mapped[str | None] = mapped_column(String(50), unique=True, index=True)
    unit: Mapped[str | None] = mapped_column(String(50))  # "kg", "L", "unit"
    # Stable ID from the source system (e.g. "fuel_SP95", "off_3017620422003")
    external_id: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)

    observations: Mapped[list[PriceObservation]] = relationship(back_populates="product")
