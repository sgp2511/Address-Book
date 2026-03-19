"""
API router for address CRUD and proximity search.

All endpoints are kept deliberately lean — business logic lives in the
``crud`` module, and error handling is delegated to the global exception
handlers registered in ``main.py``.  This avoids redundant try/except
blocks and keeps each route focused on its HTTP concern.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app import crud
from app.database import get_db
from app.schemas import (
    AddressCreate,
    AddressDistanceResponse,
    AddressResponse,
    AddressUpdate,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/addresses", tags=["Addresses"])

# Type alias for the DB dependency to keep signatures concise.
DbSession = Annotated[AsyncSession, Depends(get_db)]


# ---------------------------------------------------------------------------
# CREATE
# ---------------------------------------------------------------------------
@router.post(
    "",
    response_model=AddressResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new address",
)
async def create_address(payload: AddressCreate, db: DbSession):
    """Create a new address record with the provided details.

    All fields are required, including latitude and longitude.
    Validation errors return **422 Unprocessable Entity**.
    """
    logger.info("POST /addresses – creating new address in %s, %s", payload.city, payload.country)
    return await crud.create_address(db, payload)


# ---------------------------------------------------------------------------
# READ – list
# ---------------------------------------------------------------------------
@router.get(
    "",
    response_model=list[AddressResponse],
    summary="List all addresses",
)
async def list_addresses(
    db: DbSession,
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=500, description="Max records to return"),
):
    """Return a paginated list of addresses ordered by ID."""
    logger.debug("GET /addresses – skip=%d, limit=%d", skip, limit)
    return await crud.get_addresses(db, skip=skip, limit=limit)


# ---------------------------------------------------------------------------
# READ – proximity search
# ---------------------------------------------------------------------------
@router.get(
    "/nearby",
    response_model=list[AddressDistanceResponse],
    summary="Find addresses within a given distance",
)
async def get_nearby_addresses(
    db: DbSession,
    latitude: float = Query(..., ge=-90, le=90, description="Reference latitude"),
    longitude: float = Query(..., ge=-180, le=180, description="Reference longitude"),
    distance_km: float = Query(..., gt=0, description="Search radius in kilometres"),
):
    """Return all addresses within **distance_km** of the given coordinates.

    Results are sorted by distance (ascending) and include a ``distance_km``
    field indicating how far each address is from the reference point.
    """
    logger.info(
        "GET /addresses/nearby – lat=%.4f, lng=%.4f, radius=%.1f km",
        latitude,
        longitude,
        distance_km,
    )
    results = await crud.get_addresses_nearby(db, latitude, longitude, distance_km)

    # Build response objects that include the distance.
    return [
        AddressDistanceResponse.model_validate(
            {**AddressResponse.model_validate(addr).model_dump(), "distance_km": dist}
        )
        for addr, dist in results
    ]


# ---------------------------------------------------------------------------
# READ – single
# ---------------------------------------------------------------------------
@router.get(
    "/{address_id}",
    response_model=AddressResponse,
    summary="Get a single address",
)
async def get_address(address_id: int, db: DbSession):
    """Retrieve a single address by its ID.

    Returns **404 Not Found** if the address does not exist.
    """
    logger.debug("GET /addresses/%s", address_id)
    return await crud.get_address(db, address_id)


# ---------------------------------------------------------------------------
# UPDATE – full replacement
# ---------------------------------------------------------------------------
@router.put(
    "/{address_id}",
    response_model=AddressResponse,
    summary="Fully update an address",
)
async def full_update_address(address_id: int, payload: AddressCreate, db: DbSession):
    """Replace all fields of an existing address.

    Uses the same schema as creation (all fields required).
    Returns **404 Not Found** if the address does not exist.
    """
    logger.info("PUT /addresses/%s – full update", address_id)
    # Convert AddressCreate to AddressUpdate so we can reuse the update logic.
    update_payload = AddressUpdate(**payload.model_dump())
    return await crud.update_address(db, address_id, update_payload)


# ---------------------------------------------------------------------------
# UPDATE – partial
# ---------------------------------------------------------------------------
@router.patch(
    "/{address_id}",
    response_model=AddressResponse,
    summary="Partially update an address",
)
async def partial_update_address(address_id: int, payload: AddressUpdate, db: DbSession):
    """Update one or more fields of an existing address.

    Only the fields included in the request body are changed.
    Returns **404 Not Found** if the address does not exist.
    """
    logger.info("PATCH /addresses/%s – partial update", address_id)
    return await crud.update_address(db, address_id, payload)


# ---------------------------------------------------------------------------
# DELETE
# ---------------------------------------------------------------------------
@router.delete(
    "/{address_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an address",
)
async def delete_address(address_id: int, db: DbSession):
    """Delete an address by its ID.

    Returns **204 No Content** on success, **404 Not Found** if the address
    does not exist.
    """
    logger.info("DELETE /addresses/%s", address_id)
    await crud.delete_address(db, address_id)
    # 204 – no body returned.
    return None
