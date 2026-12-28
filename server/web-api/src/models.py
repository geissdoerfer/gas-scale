"""
SQLAlchemy ORM models for database tables.
"""
import secrets

from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Table, TIMESTAMP
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.database import Base


class User(Base):
    """User model for authentication and authorization"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)  # 'admin' or 'user'
    # Login lockout state - see auth.MAX_FAILED_LOGIN_ATTEMPTS. Reset to 0/None on any
    # successful login; failed_login_attempts increments on each wrong password and
    # trips locked_until once it crosses the threshold.
    failed_login_attempts = Column(Integer, nullable=False, default=0, server_default="0")
    locked_until = Column(TIMESTAMP(timezone=True), nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    device_access = relationship("UserDeviceAccess", back_populates="user", cascade="all, delete-orphan")


class Device(Base):
    """Device model for IoT devices"""
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(String(50), unique=True, nullable=False, index=True)
    offset = Column(Float, default=0.0, nullable=False, server_default="0.0")
    gain = Column(Float, default=1.0, nullable=False, server_default="1.0")
    # Printed as a QR code on the device label; used by the Android app to self-pair
    # without a user account (POST /devices/pair). Static and reusable, not one-time.
    pairing_secret = Column(
        String(64), unique=True, nullable=False, index=True,
        default=lambda: secrets.token_hex(16)
    )
    # Gas capacity, one of schemas.CylinderType's values, and the empty cylinder's weight
    # as entered by the user. Null until set in the app or dashboard. Both are needed for
    # the server-side gas percentage calculation.
    cylinder_type = Column(String(10), nullable=True)
    tare_kg = Column(Float, nullable=True)
    # The stable, hysteresis-gated percentage actually shown to users (see
    # fill_level.update_displayed_percentage) - null until there's a reading to compute
    # one from. This is state, not a cache: it only moves down freely, and only jumps up
    # on a decisive increase, so it can't be recomputed from scratch on every read.
    displayed_fill_percentage = Column(Integer, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    user_access = relationship("UserDeviceAccess", back_populates="device", cascade="all, delete-orphan")


class UserDeviceAccess(Base):
    """Many-to-many relationship between users and devices"""
    __tablename__ = "user_device_access"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"), primary_key=True)
    assigned_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="device_access")
    device = relationship("Device", back_populates="user_access")


class SensorReading(Base):
    """Sensor reading model (read-only, managed by MQTT ingestor)"""
    __tablename__ = "sensor_readings"

    time = Column(TIMESTAMP(timezone=True), primary_key=True)
    device_id = Column(String(50), primary_key=True, index=True)
    raw_value = Column(Float, nullable=True)
    battery_voltage = Column(Float, nullable=True)
    temperature = Column(Float, nullable=True)
