from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.sql import text

from prixwatch.api.deps import Db
from prixwatch.models import PriceObservation, Product, Store
from prixwatch.schemas.price import PricePoint
from prixwatch.schemas.product import ProductCreate, ProductRead

router = APIRouter()


@router.get("/", response_model=list[ProductRead])
async def list_products(db: Db, skip: int = 0, limit: int = 100):
    result = await db.execute(select(Product).offset(skip).limit(limit))
    return result.scalars().all()


@router.post("/", response_model=ProductRead, status_code=201)
async def create_product(body: ProductCreate, db: Db):
    product = Product(**body.model_dump())
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


@router.get("/{product_id}", response_model=ProductRead)
async def get_product(product_id: int, db: Db):
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    return product


@router.get("/{product_id}/evolution", response_model=list[PricePoint])
async def get_price_evolution(
    product_id: int,
    db: Db,
    days: int = Query(30, ge=1, le=365),
):
    """Price time-series for a product over the last N days."""
    if not await db.get(Product, product_id):
        raise HTTPException(404, "Product not found")

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    stmt = (
        select(
            PriceObservation.price,
            PriceObservation.observed_at,
            Store.name.label("store_name"),
            Store.brand.label("store_brand"),
        )
        .join(Store, PriceObservation.store_id == Store.id)
        .where(
            PriceObservation.product_id == product_id,
            PriceObservation.observed_at >= cutoff,
        )
        .order_by(PriceObservation.observed_at.asc())
    )
    result = await db.execute(stmt)
    return [PricePoint(**row._mapping) for row in result]


@router.get("/{product_id}/cheapest", response_model=list[PricePoint])
async def get_cheapest_stores(
    product_id: int,
    db: Db,
    city: str | None = None,
    limit: int = Query(10, ge=1, le=50),
):
    """Latest price per store for a product, sorted cheapest first."""
    if not await db.get(Product, product_id):
        raise HTTPException(404, "Product not found")

    rows = await db.execute(
        text("""
            SELECT q.price, q.observed_at, s.name AS store_name, s.brand AS store_brand
            FROM (
                SELECT DISTINCT ON (store_id) store_id, price, observed_at
                FROM price_observations
                WHERE product_id = :product_id
                ORDER BY store_id, observed_at DESC
            ) q
            JOIN stores s ON s.id = q.store_id
            WHERE (:city IS NULL OR LOWER(s.city) = LOWER(:city))
            ORDER BY q.price ASC
            LIMIT :limit
        """),
        {"product_id": product_id, "city": city, "limit": limit},
    )
    return [PricePoint(**row._mapping) for row in rows]
