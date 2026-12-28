"""
Tests for the account-less device pairing endpoints (/devices/pair, /devices/me/*).
"""
import pytest
from datetime import datetime

from src import models


@pytest.fixture
def device_token(client, sample_device):
    """Pair with sample_device and return its device-scoped access token."""
    response = client.post(
        "/devices/pair",
        json={"device_id": sample_device.device_id, "secret": sample_device.pairing_secret},
    )
    return response.json()["access_token"]


@pytest.fixture
def device_auth_headers(device_token):
    return {"Authorization": f"Bearer {device_token}"}


@pytest.mark.devices
class TestPairDevice:
    def test_pair_with_correct_secret(self, client, sample_device):
        response = client.post(
            "/devices/pair",
            json={"device_id": sample_device.device_id, "secret": sample_device.pairing_secret},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["device_id"] == sample_device.device_id
        assert data["token_type"] == "bearer"
        assert data["access_token"]

    def test_pair_with_wrong_secret(self, client, sample_device):
        response = client.post(
            "/devices/pair",
            json={"device_id": sample_device.device_id, "secret": "wrong-secret"},
        )
        assert response.status_code == 401

    def test_pair_with_unknown_device(self, client):
        response = client.post(
            "/devices/pair",
            json={"device_id": "does-not-exist", "secret": "whatever"},
        )
        assert response.status_code == 401

    def test_device_token_rejected_by_user_endpoints(self, client, device_token):
        """A device-scoped token must not work as a user token."""
        response = client.get("/devices", headers={"Authorization": f"Bearer {device_token}"})
        assert response.status_code == 401

    def test_user_token_rejected_by_device_endpoints(self, client, auth_headers_admin):
        """A user token must not work as a device token."""
        response = client.get("/devices/me/status", headers=auth_headers_admin)
        assert response.status_code == 401


@pytest.mark.devices
class TestCylinderType:
    def test_set_cylinder_type(self, client, device_auth_headers):
        response = client.patch(
            "/devices/me/cylinder",
            json={"cylinder_type": "12.5kg", "tare_kg": 14.0},
            headers=device_auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["cylinder_type"] == "12.5kg"
        assert data["tare_kg"] == 14.0
        assert data["status"] == "no_data"  # no sensor reading yet

    def test_change_recomputes_percentage(self, client, device_auth_headers, sample_device, db_session):
        db_session.add(models.SensorReading(
            time=datetime.utcnow(), device_id=sample_device.device_id, raw_value=8.9, battery_voltage=4.0
        ))
        db_session.commit()

        def set_cylinder(cylinder_type, tare_kg):
            return client.patch(
                "/devices/me/cylinder", json={"cylinder_type": cylinder_type, "tare_kg": tare_kg}, headers=device_auth_headers
            ).json()["percentage_remaining"]

        assert set_cylinder("12.5kg", 14.0) == 0
        assert set_cylinder("6kg", 8.0) == 15  # (8.9-8)/6, not held at 0 by hysteresis

    @pytest.mark.parametrize("size", ["3kg", "5kg", "6kg", "7.5kg", "12.5kg", "50kg", "60kg"])
    def test_every_size_half_full(self, client, device_auth_headers, sample_device, db_session, size):
        half_full = 10.0 + float(size.removesuffix("kg")) / 2
        db_session.add(models.SensorReading(
            time=datetime.utcnow(), device_id=sample_device.device_id, raw_value=half_full, battery_voltage=4.0
        ))
        db_session.commit()

        response = client.patch(
            "/devices/me/cylinder", json={"cylinder_type": size, "tare_kg": 10.0}, headers=device_auth_headers
        )
        assert response.json()["percentage_remaining"] == 50

    @pytest.mark.parametrize("body", [
        {}, {"tare_kg": None}, {"tare_kg": 0}, {"tare_kg": -1}, {"tare_kg": 100.1}, {"tare_kg": "NaN"},
    ])
    def test_tare_is_required_and_bounded(self, client, device_auth_headers, body):
        response = client.patch(
            "/devices/me/cylinder", json={"cylinder_type": "6kg", **body}, headers=device_auth_headers
        )
        assert response.status_code == 422

    def test_type_without_tare_is_not_configured(self, client, device_auth_headers, sample_device, db_session):
        """Devices configured before the tare was user-entered keep their size."""
        sample_device.cylinder_type = "6kg"
        db_session.commit()

        data = client.get("/devices/me/status", headers=device_auth_headers).json()
        assert data["status"] == "not_configured"
        assert data["cylinder_type"] == "6kg"
        assert data["percentage_remaining"] is None

    def test_set_invalid_cylinder_type(self, client, device_auth_headers):
        response = client.patch(
            "/devices/me/cylinder",
            json={"cylinder_type": "9001kg", "tare_kg": 8.0},
            headers=device_auth_headers,
        )
        assert response.status_code == 422

    def test_set_cylinder_type_requires_device_token(self, client):
        response = client.patch("/devices/me/cylinder", json={"cylinder_type": "12.5kg", "tare_kg": 14.0})
        assert response.status_code in (401, 403)


@pytest.mark.devices
class TestDeviceStatus:
    def test_status_not_configured(self, client, device_auth_headers):
        response = client.get("/devices/me/status", headers=device_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "not_configured"
        assert data["cylinder_type"] is None
        assert data["percentage_remaining"] is None

    def test_status_no_data(self, client, device_auth_headers):
        client.patch("/devices/me/cylinder", json={"cylinder_type": "12.5kg", "tare_kg": 14.0}, headers=device_auth_headers)
        response = client.get("/devices/me/status", headers=device_auth_headers)
        data = response.json()
        assert data["status"] == "no_data"
        assert data["percentage_remaining"] is None

    def test_status_with_reading(self, client, device_auth_headers, sample_device, db_session):
        client.patch("/devices/me/cylinder", json={"cylinder_type": "12.5kg", "tare_kg": 14.0}, headers=device_auth_headers)

        # raw_value passes straight through since offset=0.0/gain=1.0 by default.
        reading = models.SensorReading(
            time=datetime.utcnow(),
            device_id=sample_device.device_id,
            raw_value=20.25,  # tare 14.0 + half of 12.5
            battery_voltage=12.6,
            temperature=23.0,
        )
        db_session.add(reading)
        db_session.commit()

        response = client.get("/devices/me/status", headers=device_auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["percentage_remaining"] == 50
        assert data["battery_percentage"] is not None
        assert data["battery_voltage"] == 12.6

    def test_status_low_battery(self, client, device_auth_headers, sample_device, db_session):
        client.patch("/devices/me/cylinder", json={"cylinder_type": "12.5kg", "tare_kg": 14.0}, headers=device_auth_headers)

        reading = models.SensorReading(
            time=datetime.utcnow(),
            device_id=sample_device.device_id,
            raw_value=20.0,
            battery_voltage=3.0,  # below cylinder_specs.LOW_BATTERY_VOLTAGE (3.4)
            temperature=23.0,
        )
        db_session.add(reading)
        db_session.commit()

        response = client.get("/devices/me/status", headers=device_auth_headers)
        data = response.json()
        assert data["status"] == "low_battery"
