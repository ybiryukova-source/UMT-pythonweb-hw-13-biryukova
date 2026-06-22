from datetime import date, timedelta
from sqlalchemy.orm import Session

from models import Contact, User
from schemas import ContactCreate, ContactUpdate, UserCreate
from auth import hash_password, verify_password

def get_user_by_email(db: Session, email: str):
    """
    Retrieve a user from the database by their email address.

    Args:
        db: Database session.
        email: User email address to search for.

    Returns:
        User object if found, or None.
    """
    return db.query(User).filter(User.email == email).first()


def create_user(db: Session, user: UserCreate):
    """
    Create a new user in the database.

    Args:
        db: Database session.
        user: User creation data schema containing email and password.

    Returns:
        User object if created successfully, or None if user already exists.
    """
    db_user = get_user_by_email(db, user.email)
    if db_user:
        return None  

    new_user = User(
        email=user.email,
        password=hash_password(user.password)  
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


def authenticate_user(db: Session, email: str, password: str):
    """
    Authenticate a user by validating their email and password.

    Args:
        db: Database session.
        email: User email address.
        password: Plain text password.

    Returns:
        User object if credentials are valid, or None.
    """
    user = get_user_by_email(db, email)
    if not user:
        return None
    
    if not verify_password(password, user.password):
        return None
        
    return user


def create_contact(db: Session, contact: ContactCreate, user_id: int):
    """
    Create a new contact for the authenticated user.

    Args:
        db: Database session.
        contact: Contact creation data schema.
        user_id: ID of the user who owns the contact.

    Returns:
        Contact object.
    """
    new_contact = Contact(**contact.model_dump(), user_id=user_id)
    db.add(new_contact)
    db.commit()
    db.refresh(new_contact)
    return new_contact


def get_contacts(db: Session, user_id: int):
    """
    Retrieve all contacts belonging to a specific user.

    Args:
        db: Database session.
        user_id: ID of the user who owns the contacts.

    Returns:
        List of Contact objects.
    """
    return db.query(Contact).filter(Contact.user_id == user_id).all()


def get_contact(db: Session, contact_id: int, user_id: int):
    """
    Retrieve a single specific contact by its ID and owner ID.

    Args:
        db: Database session.
        contact_id: ID of the contact to retrieve.
        user_id: ID of the user who owns the contact.

    Returns:
        Contact object if found, or None.
    """
    return db.query(Contact).filter(Contact.id == contact_id, Contact.user_id == user_id).first()


def update_contact(db: Session, contact_id: int, contact_data: ContactUpdate, user_id: int):
    """
    Update an existing contact's parameters.

    Args:
        db: Database session.
        contact_id: ID of the contact to update.
        contact_data: Updated contact data schema.
        user_id: ID of the user who owns the contact.

    Returns:
        Updated Contact object if found, or None.
    """
    contact = get_contact(db, contact_id, user_id)
    if contact:
        for key, value in contact_data.model_dump().items():
            setattr(contact, key, value)
        db.commit()
        db.refresh(contact)
    return contact


def delete_contact(db: Session, contact_id: int, user_id: int):
    """
    Delete a specific contact from the database.

    Args:
        db: Database session.
        contact_id: ID of the contact to delete.
        user_id: ID of the user who owns the contact.

    Returns:
        Deleted Contact object if found, or None.
    """
    contact = get_contact(db, contact_id, user_id)
    if contact:
        db.delete(contact)
        db.commit()
    return contact


def search_contacts(
    db: Session,
    user_id: int,
    first_name: str = None,
    last_name: str = None,
    email: str = None
):
    """
    Search contacts matching specific query criteria using case-insensitive partial match.

    Args:
        db: Database session.
        user_id: ID of the user who owns the contacts.
        first_name: Filter query for the first name. Defaults to None.
        last_name: Filter query for the last name. Defaults to None.
        email: Filter query for the email. Defaults to None.

    Returns:
        List of matching Contact objects.
    """
    query = db.query(Contact).filter(Contact.user_id == user_id)
    if first_name:
        query = query.filter(Contact.first_name.ilike(f"%{first_name}%"))
    if last_name:
        query = query.filter(Contact.last_name.ilike(f"%{last_name}%"))
    if email:
        query = query.filter(Contact.email.ilike(f"%{email}%"))
    return query.all()


def upcoming_birthdays(db: Session, user_id: int):
    """
    Get all contacts who have birthdays within the next 7 days.

    Args:
        db: Database session.
        user_id: ID of the user who owns the contacts.

    Returns:
        List of Contact objects with upcoming birthdays.
    """
    contacts = db.query(Contact).filter(Contact.user_id == user_id).all()
    today = date.today()
    next_week = today + timedelta(days=7)
    result = []

    for contact in contacts:
        try:
            birthday_this_year = contact.birthday.replace(year=today.year)
        except ValueError:
            birthday_this_year = contact.birthday.replace(year=today.year, day=28)

        if today <= birthday_this_year <= next_week:
            result.append(contact)
            
    return result