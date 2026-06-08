from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from prixwatch.api.deps import Db
from prixwatch.models import PriceObservation, Product, Store
from prixwatch.schemas.price import PriceObservationCreate, PriceObservationRead

router = APIRouter()


@router.post("/", response_model=PriceObservationRead, status_code=201)
async def record_price(body: PriceObservationCreate, db: Db):
    """Manually record a price observation."""
    if not await db.get(Product, body.product_id):
        raise HTTPException(404, "Product not found")
    if not await db.get(Store, body.store_id):
        raise HTTPException(404, "Store not found")

    obs = PriceObservation(**body.model_dump())
    db.add(obs)
    await db.commit()
    await db.refresh(obs)
    return obs


@router.get("/latest", response_model=list[PriceObservationRead])
async def get_latest_prices(db: Db, limit: int = 50):
    """Most recently recorded price observations."""
    result = await db.execute(
        select(PriceObservation)
        .order_by(PriceObservation.observed_at.desc())
        .limit(limit)
    )
    return result.scalars().all()
