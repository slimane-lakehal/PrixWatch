from pydantic import BaseModel


class StoreBase(BaseModel):
    name: str
    brand: str | None = None
    city: str | None = None
    postal_code: str | None = None
    lat: float | None = None
    lng: float | None = None


class StoreCreate(StoreBase):
    pass


class StoreRead(StoreBase):
    id: int

    model_config = {"from_attributes": True}
