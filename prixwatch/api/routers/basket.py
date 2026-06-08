from collections import defaultdict

from fastapi import APIRouter
from sqlalchemy.sql import text

from prixwatch.api.deps import Db
from prixwatch.schemas.price import BasketCompareRequest, BasketStoreSummary

router = APIRouter()


@router.post("/compare", response_model=list[BasketStoreSummary])
async def compare_basket(body: BasketCompareRequest, db: Db):
    """
    Compare total basket cost across stores.
    Returns stores sorted by (missing items ASC, total price ASC).
    """
    if not body.items:
        return []

    product_ids = [item.product_id for item in body.items]
    qty_map = {item.product_id: item.quantity for item in body.items}

    rows = await db.execute(
        text("""
            SELECT q.product_id, q.store_id, q.price, s.name AS store_name, s.brand AS store_brand
            FROM (
                SELECT DISTINCT ON (product_id, store_id) product_id, store_id, price
                FROM price_observations
                WHERE product_id = ANY(:product_ids)
                ORDER BY product_id, store_id, observed_at DESC
            ) q
            JOIN stores s ON s.id = q.store_id
        """),
        {"product_ids": product_ids},
    )

    store_info: dict[int, dict] = {}
    store_prices: dict[int, dict[int, float]] = defaultdict(dict)

    for row in rows:
        sid = row.store_id
        store_info[sid] = {
            "store_id": sid,
            "store_name": row.store_name,
            "store_brand": row.store_brand,
        }
        store_prices[sid][row.product_id] = float(row.price)

    summaries = []
    for sid, prices in store_prices.items():
        total = sum(prices[pid] * qty_map[pid] for pid in prices if pid in qty_map)
        missing = [pid for pid in product_ids if pid not in prices]
        summaries.append(BasketStoreSummary(
            **store_info[sid],
            total_price=round(total, 2),
            missing_products=missing,
        ))

    return sorted(summaries, key=lambda x: (len(x.missing_products), x.total_price))
