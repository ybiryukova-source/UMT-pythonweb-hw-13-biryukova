import pytest
from jose import jwt
import os
from auth import create_access_token

def test_create_access_token():
    data = {"sub": "1"}
    token = create_access_token(data)
    
    assert token is not None
    
    # Декодуємо токен назад для перевірки вмісту
    payload = jwt.decode(
        token, 
        os.getenv("SECRET_KEY", "supersecretkey123"), 
        algorithms=[os.getenv("ALGORITHM", "HS256")]
    )
    assert payload.get("sub") == "1"