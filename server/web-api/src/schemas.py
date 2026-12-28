"""
Pydantic schemas for request/response validation.
"""
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator, model_validator
from typing import Optional, List
from datetime import datetime
from enum import Enum


# Enums
class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"


class CylinderType(str, Enum):
    """Gas capacity - keep in sync with cylinder_specs.GAS_CAPACITY_KG."""
    KG_3 = "3kg"
    KG_5 = "5kg"
    KG_6 = "6kg"
    KG_7_5 = "7.5kg"
    KG_12_5 = "12.5kg"
    KG_50 = "50kg"
    KG_60 = "60kg"


# User Schemas
class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    role: UserRole


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)


class UserUpdate(BaseModel):
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    password: Optional[str] = Field(None, min_length=8)
    role: Optional[UserRole] = None


class UserResponse(UserBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserWithDevices(UserResponse):
    assigned_devices: List['DeviceResponse'] = []


# Device Schemas
class DeviceBase(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=50)


class DeviceCreate(DeviceBase):
    # Printed on the device's label (QR code) before the device is ever created here -
    # see labels/generate_labels.py. The caller supplies it; the server used to generate
    # its own, which no longer matches what's already printed.
    pairing_secret: str = Field(..., min_length=1, max_length=64)
    offset: float = 0.0
    gain: float = 1.0

    @field_validator("gain")
    @classmethod
    def gain_must_be_nonzero(cls, v: float) -> float:
        if v == 0:
            raise ValueError("gain must not be zero")
        return v


class DeviceCalibration(BaseModel):
    offset: float = Field(..., description="Calibration offset value")
    # Not gt=0: a load cell/HX711 wiring can legitimately produce a negative-going raw
    # value as weight increases, requiring a negative gain to invert it. Only zero (which
    # would zero out every weight reading) is actually invalid.
    gain: float = Field(..., description="Calibration gain/scale factor (must be non-zero)")

    @field_validator("gain")
    @classmethod
    def gain_must_be_nonzero(cls, v: float) -> float:
        if v == 0:
            raise ValueError("gain must not be zero")
        return v


class CalibrationFromReferenceRequest(BaseModel):
    """
    Two-point calibration input: a reading with nothing on the device, and a reading
    with a known reference weight on it. Computes offset/gain
    (weight = (raw_value + offset) * gain) from these - see
    calibration.calibration_from_two_point - as a convenience for filling in
    DeviceCalibration's fields, for anyone who'd rather not compute them by hand.
    """
    zero_reading: float = Field(..., description="Raw reading with nothing on the device")
    reference_reading: float = Field(..., description="Raw reading with reference_weight on the device")
    reference_weight: float = Field(..., description="Known weight in kg on the device for reference_reading (must be non-zero)")

    @field_validator("reference_weight")
    @classmethod
    def reference_weight_must_be_nonzero(cls, v: float) -> float:
        if v == 0:
            raise ValueError("reference_weight must not be zero")
        return v

    @model_validator(mode="after")
    def readings_must_differ(self) -> "CalibrationFromReferenceRequest":
        if self.reference_reading == self.zero_reading:
            raise ValueError("reference_reading must differ from zero_reading")
        return self


class CalibrationFromReferenceResponse(BaseModel):
    offset: float
    gain: float


class DeviceResponse(DeviceBase):
    id: int
    offset: float
    gain: float
    cylinder_type: Optional[CylinderType] = None
    tare_kg: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DeviceWithLatestReading(DeviceResponse):
    latest_reading: Optional['SensorReadingResponse'] = None
    status: Optional[str] = "unknown"
    # Gas remaining, from the same calculation as /devices/me/status - None until
    # cylinder_type and tare_kg are set (app or dashboard) and there's at least one reading.
    percentage_remaining: Optional[int] = None


class DeviceCreateResponse(DeviceResponse):
    """Echoes back the pairing_secret the caller supplied, so the UI can confirm it was
    stored as typed/uploaded - it's no longer server-generated, so there's nothing secret
    about returning it here that the caller doesn't already have."""
    pairing_secret: str


class BulkDeviceImportSkipped(BaseModel):
    device_id: str
    reason: str


class BulkDeviceImportResult(BaseModel):
    """Result of POST /devices/bulk-import (admin only) - imports a
    labels/generate_labels.py-style CSV (columns: device_id,secret)."""
    created: List[str]
    skipped: List[BulkDeviceImportSkipped]


# Account-less device pairing schemas (Android app; see android/app_plan.md)
class DevicePairRequest(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=50)
    secret: str = Field(..., min_length=1)


class DevicePairResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    device_id: str


class CylinderUpdateRequest(BaseModel):
    cylinder_type: CylinderType
    # Required: it differs between cylinders of the same size, so there's no usable default.
    tare_kg: float = Field(..., gt=0, le=100, description="Empty weight of the cylinder in kg")


class DeviceStatusResponse(BaseModel):
    device_id: str
    cylinder_type: Optional[CylinderType] = None
    tare_kg: Optional[float] = None
    percentage_remaining: Optional[int] = None
    battery_percentage: Optional[int] = None
    battery_voltage: Optional[float] = None
    last_updated: Optional[datetime] = None
    status: str  # ok | low_battery | not_configured | no_data


# Sensor Reading Schemas
class SensorReadingResponse(BaseModel):
    time: datetime
    device_id: str
    raw_value: Optional[float] = None
    weight: Optional[float] = None  # kg; calculated as (raw_value + offset) * gain
    battery_voltage: Optional[float] = None
    temperature: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class SensorReadingList(BaseModel):
    device_id: str
    readings: List[SensorReadingResponse]
    count: int
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None


class FillLevelHistoryPoint(BaseModel):
    time: datetime
    percentage_remaining: int


class FillLevelHistoryResponse(BaseModel):
    """A sparse step function - one point per actual change in the displayed fill
    level, not one per reading. See fill_level.compute_fill_level_history."""
    device_id: str
    points: List[FillLevelHistoryPoint]
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None


class AggregateReading(BaseModel):
    bucket: datetime
    device_id: str
    avg_weight: Optional[float] = None
    min_weight: Optional[float] = None
    max_weight: Optional[float] = None
    avg_battery_voltage: Optional[float] = None
    min_battery_voltage: Optional[float] = None
    max_battery_voltage: Optional[float] = None
    avg_temperature: Optional[float] = None
    min_temperature: Optional[float] = None
    max_temperature: Optional[float] = None
    reading_count: int

    model_config = ConfigDict(from_attributes=True)


class AggregateList(BaseModel):
    device_id: str
    interval: str
    aggregates: List[AggregateReading]
    count: int


# Authentication Schemas
class LoginRequest(BaseModel):
    username: str
    password: str


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class TokenRefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# Device Assignment Schemas
class DeviceAssignment(BaseModel):
    user_id: int


class DeviceAssignmentResponse(BaseModel):
    message: str
    device_id: str
    user_id: int


# Dashboard Schemas
class DashboardDevice(DeviceWithLatestReading):
    pass


class DashboardResponse(BaseModel):
    devices: List[DashboardDevice]
    total: int
    user: UserResponse


# Generic Response Schemas
class MessageResponse(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: str
    timestamp: datetime


# Rebuild models with forward references
UserWithDevices.model_rebuild()
DeviceWithLatestReading.model_rebuild()
DashboardDevice.model_rebuild()
DashboardResponse.model_rebuild()
