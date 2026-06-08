"""
Tests for /products routes.

The `client` fixture (from conftest.py) gives us an HTTP client that talks
directly to the FastAPI app, using a real database that is rolled back after
each test.

Naming convention: test_<what it does>_<expected outcome>
"""

from httpx import AsyncClient


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
async def _create_product(client: AsyncClient, **overrides) -> dict:
    """POST a product and return the response JSON. Fails the test on error."""
    payload = {"name": "SP95", "category": "carburant", "unit": "L"} | overrides
    resp = await client.post("/products/", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------
async def test_list_products_empty(client: AsyncClient):
    """With no data in the DB the endpoint should return an empty list."""
    resp = await client.get("/products/")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_list_products_returns_created(client: AsyncClient):
    """Products we create should appear in the list."""
    await _create_product(client, name="Gazole")
    await _create_product(client, name="SP95")

    resp = await client.get("/products/")
    assert resp.status_code == 200
    names = [p["name"] for p in resp.json()]
    assert "Gazole" in names
    assert "SP95" in names


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------
async def test_create_product_returns_201(client: AsyncClient):
    resp = await client.post(
        "/products/",
        json={"name": "E85", "category": "carburant", "unit": "L"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "E85"
    assert "id" in data  # the DB assigned an id


async def test_create_product_persists(client: AsyncClient):
    """After creation, GET by id should return the same product."""
    created = await _create_product(client, name="GPLc")
    resp = await client.get(f"/products/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "GPLc"


# ---------------------------------------------------------------------------
# Get by id
# ---------------------------------------------------------------------------
async def test_get_product_not_found(client: AsyncClient):
    """Requesting a non-existent id should return 404."""
    resp = await client.get("/products/99999")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Price evolution (basic — no observations, just checks the route exists)
# ---------------------------------------------------------------------------
async def test_price_evolution_empty(client: AsyncClient):
    """Evolution endpoint on a product with no observations returns []."""
    product = await _create_product(client, name="E10")
    resp = await client.get(f"/products/{product['id']}/evolution")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_price_evolution_product_not_found(client: AsyncClient):
    resp = await client.get("/products/99999/evolution")
    assert resp.status_code == 404
