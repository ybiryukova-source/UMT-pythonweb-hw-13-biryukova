import pytest
from unittest.mock import MagicMock, patch
from datetime import date
from models import User, Contact
from schemas import UserCreate, ContactCreate, ContactUpdate
from crud import (
    create_user,
    authenticate_user,
    create_contact,
    get_contact,
    update_contact,
    delete_contact
)

def test_create_user(db):
    user_data = UserCreate(email="test@example.com", password="password123")
    db.query().filter().first.return_value = None  
    

    db.add = MagicMock()
    db.commit = MagicMock()
    db.refresh = MagicMock()

    result = create_user(db, user_data)
    
    assert result is not None
    assert result.email == "test@example.com"

def test_authenticate_user_success(db):
    hashed_password = "hashed_password_here"  
    mock_user = User(id=1, email="test@example.com", password=hashed_password, confirmed=True)
    
    db.query().filter().first.return_value = mock_user
    
    with patch("crud.verify_password", return_value=True):
        result = authenticate_user(db, email="test@example.com", password="password123")
        
        assert result is not None
        assert result.email == "test@example.com"


def test_create_contact(db):
    contact_data = ContactCreate(
        first_name="John",
        last_name="Doe",
        email="john@example.com",
        phone="+380000000000",
        birthday=date(1990, 1, 1),
        additional_info="Friend"
    )
    user_id = 1

    result = create_contact(db, contact_data, user_id)
    
    assert result is not None
    assert result.first_name == "John"
    assert result.user_id == user_id

def test_get_contact(db):
    mock_contact = Contact(id=1, first_name="John", user_id=1)
    db.query().filter().first.return_value = mock_contact

    result = get_contact(db, contact_id=1, user_id=1)
    
    assert result == mock_contact
    assert result.first_name == "John"

def test_update_contact(db):
    mock_contact = Contact(id=1, first_name="John", user_id=1)
    db.query().filter().first.return_value = mock_contact
    
    update_data = ContactUpdate(
        first_name="Max",
        last_name="Doe",
        email="max@example.com",
        phone="+380000000000",
        birthday=date(1990, 1, 1),
        additional_info="Updated"
    )

    result = update_contact(db, contact_id=1, contact_data=update_data, user_id=1)
    
    assert result is not None
    assert result.first_name == "Max"

def test_delete_contact(db):
    mock_contact = Contact(id=1, first_name="John", user_id=1)
    db.query