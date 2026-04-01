from datetime import datetime

from pydantic import BaseModel

from prixwatch.models.price_observation import DataSource


class PriceObservationCreate(BaseModel):
    product_id: int
    store_id: int
    price: float
    source: DataSource = DataSource.MANUAL


class PriceObservationRead(BaseModel):
    id: int
    product_id: int
    store_id: int
    price: float
    observed_at: datetime
    source: DataSource

    model_config = {"from_attributes": True}


class PricePoint(BaseModel):
    """Lightweight point for time-series / cheapest-store responses."""
    price: float
    observed_at: datetime
    store_name: str | None = None
    store_brand: str | None = None


class PriceAlert(BaseModel):
    product_id: int
    product_name: str
    price_before: float
    price_after: float
    change_pct: float
    store_name: str | None = None


class BasketItem(BaseModel):
    product_id: int
    quantity: float = 1.0


class BasketCompareRequest(BaseModel):
    items: list[BasketItem]


class BasketStoreSummary(BaseModel):
    store_id: int
    store_name: str
    store_brand: str | None
    total_price: float
    missing_products: list[int]
