from pydantic import ValidationError
import pytest
from app.config import Settings
from app.database import Base, SessionLocal, engine
from app.models import User
from app.seed import seed
from sqlalchemy import select


def test_rejects_missing_or_short_jwt_secret(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="short")


def test_no_accounts_seeded_without_explicit_passwords():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed(db, Settings(seed_admin_password="", seed_user_password=""))
        assert db.scalars(select(User)).all() == []
