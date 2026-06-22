import pytest
from unittest.mock import patch, MagicMock
from main import app, get_current_user
from models import User

@pytest.fixture
def mock_user():
    return User(id=1, email="me@example.com", confirmed=True, role="user", avatar=None)

def test_get_me(client, mock_user):
    app.dependency_overrides[get_current_user] = lambda: mock_user

    response = client.get("/users/me")
    
    assert response.status_code == 200
    assert response.json()["email"] == "me@example.com"

def test_patch_avatar(client, mock_user):
    app.dependency_overrides[get_current_user] = lambda: mock_user

    with patch("cloudinary.uploader.upload", return_value={"secure_url": "http://cloudinary.com/avatar.jpg"}):
        file_data = {"file": ("avatar.png", b"fake_bytes", "image/png")}
        response = client.patch("/users/avatar", files=file_data)
        
        assert response.status_code == 200
        assert response.json()["avatar"] == "http://cloudinary.com/avatar.jpg"