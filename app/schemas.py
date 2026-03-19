"""
Pydantic schemas for request validation and response serialization.

All coordinate validations enforce:
  - latitude  : −90 to 90
  - longitude : −180 to 180

Zip-code is validated as 1–20 alphanumeric / hyphen / space characters to
accommodate international formats.
"""

import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Reusable constants
# ---------------------------------------------------------------------------
_ZIP_RE = re.compile(r"^[A-Za-z0-9\- ]{1,20}$")


# ---------------------------------------------------------------------------
# Mixins / shared validators
# ---------------------------------------------------------------------------
class _CoordinateMixin(BaseModel):
    """Shared coordinate validation logic."""

    @field_validator("latitude", check_fields=False)
    @classmethod
    def validate_latitude(cls, value: float) -> float:
        if not -90 <= value <= 90:
            raise ValueError("Latitude must be between -90 and 90 degrees.")
        return value

    @field_validator("longitude", check_fields=False)
    @classmethod
    def validate_longitude(cls, value: float) -> float:
        if not -180 <= value <= 180:
            raise ValueError("Longitude must be between -180 and 180 degrees.")
        return value


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------
class AddressCreate(_CoordinateMixin):
    """Schema for creating a new address. All fields are required."""

    street: str = Field(
        ..., min_length=1, max_length=255, examples=["123 Main St"]
    )
    city: str = Field(
        ..., min_length=1, max_length=100, examples=["New York"]
    )
    state: str = Field(
        ..., min_length=1, max_length=100, examples=["NY"]
    )
    zip_code: str = Field(
        ..., min_length=1, max_length=20, examples=["10001"]
    )
    country: str = Field(
        ..., min_length=1, max_length=100, examples=["USA"]
    )
    latitude: float = Field(
        ..., ge=-90, le=90, examples=[40.7128]
    )
    longitude: float = Field(
        ..., ge=-180, le=180, examples=[-74.0060]
    )

    @field_validator("zip_code")
    @classmethod
    def validate_zip_code(cls, value: str) -> str:
        if not _ZIP_RE.match(value):
            raise ValueError(
                "Zip code must be 1-20 characters and contain only "
                "letters, digits, hyphens, or spaces."
            )
        return value


class AddressUpdate(BaseModel):
    """Schema for partially updating an address. All fields are optional."""

    street: Optional[str] = Field(
        None, min_length=1, max_length=255, examples=["456 Oak Ave"]
    )
    city: Optional[str] = Field(
        None, min_length=1, max_length=100, examples=["Los Angeles"]
    )
    state: Optional[str] = Field(
        None, min_length=1, max_length=100, examples=["CA"]
    )
    zip_code: Optional[str] = Field(
        None, min_length=1, max_length=20, examples=["90001"]
    )
    country: Optional[str] = Field(
        None, min_length=1, max_length=100, examples=["USA"]
    )
    latitude: Optional[float] = Field(
        None, ge=-90, le=90, examples=[34.0522]
    )
    longitude: Optional[float] = Field(
        None, ge=-180, le=180, examples=[-118.2437]
    )

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and not -90 <= value <= 90:
            raise ValueError("Latitude must be between -90 and 90 degrees.")
        return value

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and not -180 <= value <= 180:
            raise ValueError("Longitude must be between -180 and 180 degrees.")
        return value

    @field_validator("zip_code")
    @classmethod
    def validate_zip_code(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not _ZIP_RE.match(value):
            raise ValueError(
                "Zip code must be 1-20 characters and contain only "
                "letters, digits, hyphens, or spaces."
            )
        return value


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------
class AddressResponse(BaseModel):
    """Schema returned for a single address."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    street: str
    city: str
    state: str
    zip_code: str
    country: str
    latitude: float
    longitude: float
    created_at: datetime
    updated_at: datetime


class AddressDistanceResponse(AddressResponse):
    """Address response enriched with distance from the query point."""

    distance_km: float = Field(
        ..., description="Distance in kilometres from the query coordinates."
    )
