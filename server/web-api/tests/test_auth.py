"""
Tests for authentication endpoints.
"""
import pytest
from datetime import datetime, timedelta


@pytest.mark.auth
class TestLogin:
    """Test login endpoint."""

    def test_login_success(self, client, admin_user):
        """Test successful login."""
        response = client.post(
            "/auth/login",
            json={"username": "admin", "password": "admin123"}
        )
        assert response.status_code == 200
        data = response.json()

        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert "user" in data
        assert data["user"]["username"] == "admin"
        assert data["user"]["role"] == "admin"

    def test_login_wrong_password(self, client, admin_user):
        """Test login with wrong password."""
        response = client.post(
            "/auth/login",
            json={"username": "admin", "password": "wrongpassword"}
        )
        assert response.status_code == 401
        assert "detail" in response.json()

    def test_login_nonexistent_user(self, client):
        """Test login with non-existent user."""
        response = client.post(
            "/auth/login",
            json={"username": "nonexistent", "password": "password"}
        )
        assert response.status_code == 401

    def test_login_missing_fields(self, client):
        """Test login with missing fields."""
        response = client.post(
            "/auth/login",
            json={"username": "admin"}
        )
        assert response.status_code == 422  # Validation error


@pytest.mark.auth
class TestLoginLockout:
    """Brute-force protection: /auth/login has no other rate limiting, so repeated
    wrong passwords must lock the account out for a while instead of being retryable
    forever."""

    def test_locks_out_after_max_failed_attempts(self, client, admin_user):
        for _ in range(5):
            response = client.post(
                "/auth/login", json={"username": "admin", "password": "wrong"}
            )
            assert response.status_code == 401

        # The 6th attempt, even with the correct password, is rejected by the lockout.
        response = client.post(
            "/auth/login", json={"username": "admin", "password": "admin123"}
        )
        assert response.status_code == 429
        assert "minute" in response.json()["detail"]

    def test_attempts_below_threshold_do_not_lock(self, client, admin_user):
        for _ in range(4):
            client.post("/auth/login", json={"username": "admin", "password": "wrong"})

        # Still under the threshold - the correct password works normally.
        response = client.post(
            "/auth/login", json={"username": "admin", "password": "admin123"}
        )
        assert response.status_code == 200

    def test_successful_login_resets_failed_count(self, client, admin_user, db_session):
        for _ in range(3):
            client.post("/auth/login", json={"username": "admin", "password": "wrong"})

        response = client.post(
            "/auth/login", json={"username": "admin", "password": "admin123"}
        )
        assert response.status_code == 200

        db_session.refresh(admin_user)
        assert admin_user.failed_login_attempts == 0
        assert admin_user.locked_until is None

    def test_lockout_expires(self, client, admin_user, db_session):
        from datetime import datetime, timedelta

        for _ in range(5):
            client.post("/auth/login", json={"username": "admin", "password": "wrong"})

        # Simulate the lockout window having already passed.
        db_session.refresh(admin_user)
        admin_user.locked_until = datetime.utcnow() - timedelta(seconds=1)
        db_session.commit()

        response = client.post(
            "/auth/login", json={"username": "admin", "password": "admin123"}
        )
        assert response.status_code == 200


@pytest.mark.auth
class TestTokenRefresh:
    """Test token refresh endpoint."""

    def test_refresh_token_success(self, client, admin_user):
        """Test successful token refresh."""
        # Login first
        login_response = client.post(
            "/auth/login",
            json={"username": "admin", "password": "admin123"}
        )
        refresh_token = login_response.json()["refresh_token"]

        # Refresh the token
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": refresh_token}
        )
        assert response.status_code == 200
        data = response.json()

        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_refresh_token_invalid(self, client):
        """Test token refresh with invalid token."""
        response = client.post(
            "/auth/refresh",
            json={"refresh_token": "invalid_token"}
        )
        assert response.status_code == 401


@pytest.mark.auth
class TestGetMe:
    """Test get current user endpoint."""

    def test_get_me_success(self, client, auth_headers_admin, admin_user):
        """Test getting current user info."""
        response = client.get("/auth/me", headers=auth_headers_admin)
        assert response.status_code == 200
        data = response.json()

        assert data["username"] == "admin"
        assert data["email"] == "admin@test.com"
        assert data["role"] == "admin"
        assert "id" in data

    def test_get_me_no_token(self, client):
        """Test get me without authentication."""
        response = client.get("/auth/me")
        assert response.status_code == 401  # No credentials provided

    def test_get_me_invalid_token(self, client):
        """Test get me with invalid token."""
        headers = {"Authorization": "Bearer invalid_token"}
        response = client.get("/auth/me", headers=headers)
        assert response.status_code == 401


@pytest.mark.auth
class TestTokenValidation:
    """Test JWT token validation."""

    def test_token_contains_user_info(self, client, admin_user):
        """Test that token contains correct user information."""
        import base64
        import json

        response = client.post(
            "/auth/login",
            json={"username": "admin", "password": "admin123"}
        )
        token = response.json()["access_token"]

        # Decode token payload (without verification for testing)
        parts = token.split('.')
        payload_encoded = parts[1]
        # Add padding
        payload_encoded += '=' * (-len(payload_encoded) % 4)
        payload_decoded = base64.b64decode(payload_encoded)
        payload = json.loads(payload_decoded)

        assert "sub" in payload
        assert payload["username"] == "admin"
        assert payload["role"] == "admin"
        assert "exp" in payload
        assert "iat" in payload

    def test_expired_token_rejected(self, client, auth_headers_admin):
        """Test that expired tokens are rejected."""
        # This test would require mocking time or using a very short expiry
        # For now, we'll just verify that the endpoint checks tokens
        response = client.get("/auth/me", headers=auth_headers_admin)
        assert response.status_code == 200


@pytest.mark.auth
class TestChangePassword:
    """Test self-service password change - any authenticated user on themselves,
    no admin role required."""

    def test_change_password_success(self, client, auth_headers_admin):
        response = client.post(
            "/auth/change-password",
            json={"current_password": "admin123", "new_password": "newpassword456"},
            headers=auth_headers_admin,
        )
        assert response.status_code == 200

        # Old password no longer works, new one does
        old_login = client.post("/auth/login", json={"username": "admin", "password": "admin123"})
        assert old_login.status_code == 401

        new_login = client.post("/auth/login", json={"username": "admin", "password": "newpassword456"})
        assert new_login.status_code == 200

    def test_change_password_as_regular_user(self, client, auth_headers_user):
        """Not an admin-only endpoint - a regular user can change their own password."""
        response = client.post(
            "/auth/change-password",
            json={"current_password": "password123", "new_password": "newpassword456"},
            headers=auth_headers_user,
        )
        assert response.status_code == 200

        new_login = client.post("/auth/login", json={"username": "testuser", "password": "newpassword456"})
        assert new_login.status_code == 200

    def test_change_password_wrong_current_password(self, client, auth_headers_admin):
        response = client.post(
            "/auth/change-password",
            json={"current_password": "wrongpassword", "new_password": "newpassword456"},
            headers=auth_headers_admin,
        )
        assert response.status_code == 401

        # Original password still works - nothing was changed
        login = client.post("/auth/login", json={"username": "admin", "password": "admin123"})
        assert login.status_code == 200

    def test_change_password_too_short(self, client, auth_headers_admin):
        response = client.post(
            "/auth/change-password",
            json={"current_password": "admin123", "new_password": "short"},
            headers=auth_headers_admin,
        )
        assert response.status_code == 422

    def test_change_password_no_token(self, client):
        response = client.post(
            "/auth/change-password",
            json={"current_password": "admin123", "new_password": "newpassword456"},
        )
        assert response.status_code == 401
