from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from prixwatch.api.deps import Db
from prixwatch.models import Store
from prixwatch.schemas.store import StoreCreate, StoreRead

router = APIRouter()


@router.get("/", response_model=list[StoreRead])
async def list_stores(db: Db, skip: int = 0, limit: int = 100):
    result = await db.execute(select(Store).offset(skip).limit(limit))
    return result.scalars().all()


@router.post("/", response_model=StoreRead, status_code=201)
async def create_store(body: StoreCreate, db: Db):
    store = Store(**body.model_dump())
    db.add(store)
    await db.commit()
    await db.refresh(store)
    return store


@router.get("/{store_id}", response_model=StoreRead)
async def get_store(store_id: int, db: Db):
    store = await db.get(Store, store_id)
    if not store:
        raise HTTPException(404, "Store not found")
    return store
