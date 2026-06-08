from contextlib import asynccontextmanager

from fastapi import FastAPI

from prixwatch.api.routers import alerts, basket, prices, products, stores
from prixwatch.scheduler.jobs import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="PrixWatch",
    version="0.1.0",
    description="Price tracking and analysis API",
    lifespan=lifespan,
)

app.include_router(products.router, prefix="/products", tags=["products"])
app.include_router(stores.router,   prefix="/stores",   tags=["stores"])
app.include_router(prices.router,   prefix="/prices",   tags=["prices"])
app.include_router(alerts.router,   prefix="/alerts",   tags=["alerts"])
app.include_router(basket.router,   prefix="/basket",   tags=["basket"])
