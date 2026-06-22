import pytest
from datetime import date
from unittest.mock import MagicMock, patch
from main import app, get_current_user
from models import User, Contact

@pytest.fixture
def mock_user():
    return User(id=1, email="user@example.com", confirmed=True, role="user")

def test_create_contact(client, mock_user):
    app.dependency_overrides[get_current_user] = lambda: mock_user
    
    mock_contact = Contact(id=1, first_name="Alex", last_name="Smith", email="alex@mail.com", phone="123", birthday=date(1995, 5, 5), user_id=1)
    
    with patch("main.create_contact", return_value=mock_contact):
        contact_json = {
            "first_name": "Alex", "last_name": "Smith", "email": "alex@mail.com",
            "phone": "123", "birthday": "1995-05-05", "additional_info": ""
        }
        response = client.post("/contacts", json=contact_json)
        assert response.status_code == 201
        assert response.json()["id"] == 1

def test_get_contacts_list(client, mock_user):
    app.dependency_overrides[get_current_user] = lambda: mock_user
    mock_contact = Contact(id=1, first_name="Alex", last_name="Smith", email="alex@mail.com", phone="123", birthday=date(1995, 5, 5), user_id=1)
    
    with patch("main.get_contacts", return_value=[mock_contact]):
        response = client.get("/contacts")
        assert response.status_code == 200
        assert len(response.json()) == 1

def test_get_contact_by_id(client, mock_user):
    app.dependency_overrides[get_current_user] = lambda: mock_user
    mock_contact = Contact(id=5, first_name="Alex", last_name="Smith", email="alex@mail.com", phone="123", birthday=date(1995, 5, 5), user_id=1)
    
    with patch("main.get_contact", return_value=mock_contact):
        response = client.get("/contacts/5")
        assert response.status_code == 200
        assert response.json()["id"] == 5

def test_put_contact(client, mock_user):
    app.dependency_overrides[get_current_user] = lambda: mock_user
    mock_contact = Contact(id=5, first_name="NewName", last_name="Smith", email="alex@mail.com", phone="123", birthday=date(1995, 5, 5), user_id=1)
    
    with patch("main.update_contact", return_value=mock_contact):
        update_json = {
            "first_name": "NewName", "last_name": "Smith", "email": "alex@mail.com",
            "phone": "123", "birthday": "1995-05-05", "additional_info": ""
        }
        response = client.put("/contacts/5", json=update_json)
        assert response.status_code == 200
        assert response.json()["first_name"] == "NewName"

def test_delete_contact(client, mock_user):
    app.dependency_overrides[get_current_user] = lambda: mock_user
    mock_contact = Contact(id=5, first_name="Alex", last_name="Smith", email="alex@mail.com", phone="123", birthday=date(1995, 5, 5), user_id=1)
    
    with patch("main.delete_contact", return_value=mock_contact):
        response = client.delete("/contacts/5")
        assert response.status_code == 200