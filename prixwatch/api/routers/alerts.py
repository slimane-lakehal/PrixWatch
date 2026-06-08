from fastapi import APIRouter, Query
from sqlalchemy.sql import text

from prixwatch.api.deps import Db
from prixwatch.schemas.price import PriceAlert

router = APIRouter()


@router.get("/top-increases", response_model=list[PriceAlert])
async def get_top_increases(
    db: Db,
    limit: int = Query(10, ge=1, le=50),
    window_days: int = Query(7, ge=1, le=30),
):
    """Products with the biggest price increase compared to the previous period."""
    rows = await db.execute(
        text("""
            WITH latest AS (
                SELECT DISTINCT ON (product_id, store_id)
                    product_id, store_id, price
                FROM price_observations
                WHERE observed_at > NOW() - (:window * INTERVAL '1 day')
                ORDER BY product_id, store_id, observed_at DESC
            ),
            previous AS (
                SELECT DISTINCT ON (product_id, store_id)
                    product_id, store_id, price
                FROM price_observations
                WHERE observed_at <= NOW() - (:window * INTERVAL '1 day')
                  AND observed_at >  NOW() - (:window * 2 * INTERVAL '1 day')
                ORDER BY product_id, store_id, observed_at DESC
            )
            SELECT
                l.product_id,
                pr.name                                          AS product_name,
                p.price                                          AS price_before,
                l.price                                          AS price_after,
                ROUND(((l.price - p.price) / p.price * 100)::numeric, 2) AS change_pct,
                s.name                                           AS store_name
            FROM latest l
            JOIN previous p  ON l.product_id = p.product_id AND l.store_id = p.store_id
            JOIN products pr ON pr.id = l.product_id
            JOIN stores s    ON s.id  = l.store_id
            WHERE p.price > 0
            ORDER BY change_pct DESC
            LIMIT :limit
        """),
        {"window": window_days, "limit": limit},
    )
    return [PriceAlert(**row._mapping) for row in rows]
