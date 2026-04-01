from pydantic import BaseModel


class ProductBase(BaseModel):
    name: str
    category: str | None = None
    barcode: str | None = None
    unit: str | None = None


class ProductCreate(ProductBase):
    pass


class ProductRead(ProductBase):
    id: int

    model_config = {"from_attributes": True}
