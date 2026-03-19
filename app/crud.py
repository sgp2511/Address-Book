"""
CRUD (Create, Read, Update, Delete) operations for the Address entity.

All functions are async and accept an ``AsyncSession`` managed by the caller
(typically the FastAPI dependency ``get_db``).

The proximity search uses the **Haversine formula** to compute great-circle
distances between geographic coordinates.  This is performed in-process
rather than in SQL because SQLite lacks native geospatial functions, and the
expected dataset size for an address book is small enough for this to be
efficient.
"""

import logging
import math

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AddressNotFoundError
from app.models import Address
from app.schemas import AddressCreate, AddressUpdate

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Haversine helper
# ---------------------------------------------------------------------------
_EARTH_RADIUS_KM = 6_371.0  # Mean radius of the Earth in kilometres.


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance in km between two points on Earth.

    Uses the Haversine formula.  Input coordinates are in **degrees**.
    """
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))

    return _EARTH_RADIUS_KM * c


# ---------------------------------------------------------------------------
# CRUD functions
# ---------------------------------------------------------------------------
async def create_address(db: AsyncSession, payload: AddressCreate) -> Address:
    """Insert a new address row and return the persisted object."""
    address = Address(**payload.model_dump())
    db.add(address)
    await db.commit()
    await db.refresh(address)
    logger.info("Created address id=%s (%s, %s)", address.id, address.city, address.country)
    return address


async def get_address(db: AsyncSession, address_id: int) -> Address:
    """Fetch a single address by primary key.

    Raises:
        AddressNotFoundError: If no address exists with the given ID.
    """
    result = await db.execute(select(Address).where(Address.id == address_id))
    address = result.scalar_one_or_none()
    if address is None:
        logger.debug("Address id=%s not found", address_id)
        raise AddressNotFoundError(address_id)
    return address


async def get_addresses(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 100,
) -> list[Address]:
    """Return a paginated list of addresses ordered by id."""
    result = await db.execute(
        select(Address).order_by(Address.id).offset(skip).limit(limit)
    )
    addresses = list(result.scalars().all())
    logger.debug("Fetched %d addresses (skip=%d, limit=%d)", len(addresses), skip, limit)
    return addresses


async def update_address(
    db: AsyncSession,
    address_id: int,
    payload: AddressUpdate,
) -> Address:
    """Apply a partial update to an existing address.

    Only fields explicitly provided (not ``None``) in the payload are changed.

    Raises:
        AddressNotFoundError: If no address exists with the given ID.
    """
    address = await get_address(db, address_id)  # Raises if not found.

    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        logger.warning("Update called for address id=%s with no fields to change", address_id)
        return address

    for field, value in update_data.items():
        setattr(address, field, value)

    await db.commit()
    await db.refresh(address)
    logger.info("Updated address id=%s, fields=%s", address_id, list(update_data.keys()))
    return address


async def delete_address(db: AsyncSession, address_id: int) -> None:
    """Delete an address by id.

    Raises:
        AddressNotFoundError: If no address exists with the given ID.
    """
    address = await get_address(db, address_id)  # Raises if not found.
    await db.delete(address)
    await db.commit()
    logger.info("Deleted address id=%s", address_id)


async def get_addresses_nearby(
    db: AsyncSession,
    latitude: float,
    longitude: float,
    distance_km: float,
) -> list[tuple[Address, float]]:
    """Return addresses within *distance_km* of the given coordinates.

    Each element is a tuple of ``(Address, distance_in_km)``, sorted by
    distance ascending.
    """
    # Fetch all addresses (acceptable for address-book-scale datasets).
    result = await db.execute(select(Address))
    all_addresses = result.scalars().all()

    nearby: list[tuple[Address, float]] = []
    for addr in all_addresses:
        dist = haversine(latitude, longitude, addr.latitude, addr.longitude)
        if dist <= distance_km:
            nearby.append((addr, round(dist, 3)))

    nearby.sort(key=lambda item: item[1])
    logger.info(
        "Proximity search (lat=%.4f, lng=%.4f, radius=%.1f km): %d match(es)",
        latitude,
        longitude,
        distance_km,
        len(nearby),
    )
    return nearby
