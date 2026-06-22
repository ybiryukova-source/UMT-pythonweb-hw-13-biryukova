import pytest
import sys
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

mock_redis = MagicMock()
sys.modules["redis_client"] = MagicMock(redis_client=mock_redis)

from main import app
from db import get_db

@pytest.fixture()
def db():
    """Фікстура для створення мок-сесії бази даних SQLAlchemy."""
    return MagicMock(spec=Session)

@pytest.fixture()
def client(db):
    """Фікстура TestClient з підміною сесії бази даних."""
    def override_get_db():
        try:
            yield db
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()