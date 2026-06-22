import pytest
from unittest.mock import MagicMock, patch
from models import User
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def test_signup_success(client, db):
    db.query().filter().first.return_value = None
    mock_user = User(id=1, email="newuser@example.com", confirmed=False, role="user")
    
    with patch("main.create_user", return_value=mock_user):
        response = client.post("/auth/signup", json={"email": "newuser@example.com", "password": "password123"})
        assert response.status_code == 201
        assert response.json()["email"] == "newuser@example.com"

def test_signup_duplicate_email(client, db):
    existing_user = User(id=1, email="existing@example.com", password="hash", confirmed=True, role="user")
    db.query().filter().first.return_value = existing_user

    with patch("main.create_user", return_value=None):
        response = client.post("/auth/signup", json={"email": "existing@example.com", "password": "password123"})
        assert response.status_code == 409

def test_login_success(client, db):

    real_hash = pwd_context.hash("password123")
    active_user = User(id=1, email="user@example.com", password=real_hash, confirmed=True, role="user")
    db.query().filter().first.return_value = active_user

    with patch("main.authenticate_user", return_value=active_user):
        response = client.post("/auth/login", json={"email": "user@example.com", "password": "password123"})
        assert response.status_code == 200
        assert "access_token" in response.json()

def test_login_wrong_password(client, db):
    real_hash = pwd_context.hash("password123")
    active_user = User(id=1, email="user@example.com", password=real_hash, confirmed=True, role="user")
    db.query().filter().first.return_value = active_user

    with patch("main.authenticate_user", return_value=None):
        response = client.post("/auth/login", json={"email": "user@example.com", "password": "wrongpassword"})
        assert response.status_code == 401