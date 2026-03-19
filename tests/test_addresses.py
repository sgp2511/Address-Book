"""
Integration tests for the Address Book API endpoints.

Covers:
- CRUD operations (create, list, get, put, patch, delete).
- Proximity search via the /addresses/nearby endpoint.
- Validation error handling (422 responses).
- Health-check endpoint.
"""

import pytest
from httpx import AsyncClient

# ---------------------------------------------------------------------------
# Sample payloads
# ---------------------------------------------------------------------------
VALID_ADDRESS = {
    "street": "1600 Amphitheatre Parkway",
    "city": "Mountain View",
    "state": "CA",
    "zip_code": "94043",
    "country": "USA",
    "latitude": 37.4220,
    "longitude": -122.0841,
}

SECOND_ADDRESS = {
    "street": "1 Apple Park Way",
    "city": "Cupertino",
    "state": "CA",
    "zip_code": "95014",
    "country": "USA",
    "latitude": 37.3349,
    "longitude": -122.0090,
}

# Far-away address (~7,700 km from California)
FAR_ADDRESS = {
    "street": "10 Downing Street",
    "city": "London",
    "state": "England",
    "zip_code": "SW1A 2AA",
    "country": "UK",
    "latitude": 51.5034,
    "longitude": -0.1276,
}


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    """GET /health returns 200 with a healthy status."""
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "healthy"}


# ---------------------------------------------------------------------------
# CREATE
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_create_address(client: AsyncClient):
    """POST /addresses with valid data returns 201 and the persisted record."""
    resp = await client.post("/addresses", json=VALID_ADDRESS)
    assert resp.status_code == 201
    data = resp.json()
    assert data["street"] == VALID_ADDRESS["street"]
    assert data["city"] == VALID_ADDRESS["city"]
    assert data["latitude"] == VALID_ADDRESS["latitude"]
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
async def test_create_address_invalid_latitude(client: AsyncClient):
    """POST /addresses with latitude out of range returns 422."""
    bad = {**VALID_ADDRESS, "latitude": 999.0}
    resp = await client.post("/addresses", json=bad)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_address_missing_field(client: AsyncClient):
    """POST /addresses with a missing required field returns 422."""
    incomplete = {k: v for k, v in VALID_ADDRESS.items() if k != "city"}
    resp = await client.post("/addresses", json=incomplete)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_address_invalid_zip(client: AsyncClient):
    """POST /addresses with an invalid zip code returns 422."""
    bad = {**VALID_ADDRESS, "zip_code": "!!!"}
    resp = await client.post("/addresses", json=bad)
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# READ — list
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_list_addresses(client: AsyncClient):
    """GET /addresses returns a list that includes previously created addresses."""
    # Ensure at least one exists.
    await client.post("/addresses", json=SECOND_ADDRESS)
    resp = await client.get("/addresses")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_list_addresses_pagination(client: AsyncClient):
    """GET /addresses respects skip and limit query params."""
    resp = await client.get("/addresses", params={"skip": 0, "limit": 1})
    assert resp.status_code == 200
    assert len(resp.json()) <= 1


# ---------------------------------------------------------------------------
# READ — single
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_get_address_by_id(client: AsyncClient):
    """GET /addresses/{id} returns the requested address."""
    create_resp = await client.post("/addresses", json=VALID_ADDRESS)
    addr_id = create_resp.json()["id"]

    resp = await client.get(f"/addresses/{addr_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == addr_id


@pytest.mark.asyncio
async def test_get_address_not_found(client: AsyncClient):
    """GET /addresses/{id} returns 404 for a non-existent id."""
    resp = await client.get("/addresses/999999")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# UPDATE — full (PUT)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_full_update_address(client: AsyncClient):
    """PUT /addresses/{id} replaces all fields."""
    create_resp = await client.post("/addresses", json=VALID_ADDRESS)
    addr_id = create_resp.json()["id"]

    updated = {**SECOND_ADDRESS}
    resp = await client.put(f"/addresses/{addr_id}", json=updated)
    assert resp.status_code == 200
    data = resp.json()
    assert data["street"] == updated["street"]
    assert data["city"] == updated["city"]


@pytest.mark.asyncio
async def test_full_update_not_found(client: AsyncClient):
    """PUT /addresses/{id} returns 404 for a non-existent id."""
    resp = await client.put("/addresses/999999", json=VALID_ADDRESS)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# UPDATE — partial (PATCH)
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_partial_update_address(client: AsyncClient):
    """PATCH /addresses/{id} updates only the provided fields."""
    create_resp = await client.post("/addresses", json=VALID_ADDRESS)
    addr_id = create_resp.json()["id"]

    resp = await client.patch(f"/addresses/{addr_id}", json={"city": "San Jose"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["city"] == "San Jose"
    # Unchanged fields stay the same.
    assert data["street"] == VALID_ADDRESS["street"]


@pytest.mark.asyncio
async def test_partial_update_not_found(client: AsyncClient):
    """PATCH /addresses/{id} returns 404 for a non-existent id."""
    resp = await client.patch("/addresses/999999", json={"city": "Nowhere"})
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# DELETE
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_delete_address(client: AsyncClient):
    """DELETE /addresses/{id} returns 204 and the address is gone."""
    create_resp = await client.post("/addresses", json=VALID_ADDRESS)
    addr_id = create_resp.json()["id"]

    del_resp = await client.delete(f"/addresses/{addr_id}")
    assert del_resp.status_code == 204

    # Confirm it's gone.
    get_resp = await client.get(f"/addresses/{addr_id}")
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_not_found(client: AsyncClient):
    """DELETE /addresses/{id} returns 404 for a non-existent id."""
    resp = await client.delete("/addresses/999999")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Proximity search
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_nearby_search(client: AsyncClient):
    """GET /addresses/nearby returns only addresses within the radius."""
    # Create one nearby (Cupertino) and one far (London).
    await client.post("/addresses", json=SECOND_ADDRESS)
    await client.post("/addresses", json=FAR_ADDRESS)

    # Search within 50 km of Mountain View — should include Cupertino but not London.
    resp = await client.get(
        "/addresses/nearby",
        params={"latitude": 37.4220, "longitude": -122.0841, "distance_km": 50},
    )
    assert resp.status_code == 200
    results = resp.json()
    cities = [r["city"] for r in results]
    assert "Cupertino" in cities
    assert "London" not in cities

    # Every result should have a distance_km field ≤ 50.
    for r in results:
        assert "distance_km" in r
        assert r["distance_km"] <= 50


@pytest.mark.asyncio
async def test_nearby_search_sorted_by_distance(client: AsyncClient):
    """Results from /addresses/nearby are sorted by ascending distance."""
    resp = await client.get(
        "/addresses/nearby",
        params={"latitude": 37.4220, "longitude": -122.0841, "distance_km": 50},
    )
    distances = [r["distance_km"] for r in resp.json()]
    assert distances == sorted(distances)


@pytest.mark.asyncio
async def test_nearby_search_invalid_params(client: AsyncClient):
    """Missing required query params returns 422."""
    resp = await client.get("/addresses/nearby")
    assert resp.status_code == 422
