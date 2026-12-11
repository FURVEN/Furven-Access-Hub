"""Idempotent seed data: default services and demo accounts for local development."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import License, LicenseStatus, Service, User, UserRole
from app.security import hash_password

logger = logging.getLogger(__name__)

SERVICES: list[dict[str, str]] = [
    {
        "code": "RECEIPT_OCR",
        "name": "Receipt OCR",
        "description": "Extract structured data from receipt images.",
        "route_path": "/apps/receipt-ocr",
    },
    {
        "code": "RPA_MONITOR",
        "name": "RPA Monitor",
        "description": "Monitor and manage RPA bot executions.",
        "route_path": "/apps/rpa-monitor",
    },
    {
        "code": "PROMPT_GENERATOR",
        "name": "Prompt Generator",
        "description": "Generate and manage reusable LLM prompts.",
        "route_path": "/apps/prompt-generator",
    },
]


def seed(db: Session, settings: Settings) -> None:
    # Services
    for spec in SERVICES:
        if db.scalar(select(Service).where(Service.code == spec["code"])) is None:
            db.add(Service(**spec))
            logger.info("Seeded service %s", spec["code"])
    db.commit()

    # Admin account
    admin = db.scalar(select(User).where(User.email == "admin@example.com"))
    if admin is None and settings.seed_admin_password is not None:
        admin = User(
            email="admin@example.com",
            hashed_password=hash_password(settings.seed_admin_password),
            full_name="Admin",
            role=UserRole.ADMIN,
        )
        db.add(admin)
        logger.info("Seeded admin account")

    # Normal user account
    user = db.scalar(select(User).where(User.email == "user@example.com"))
    if user is None and settings.seed_user_password is not None:
        user = User(
            email="user@example.com",
            hashed_password=hash_password(settings.seed_user_password),
            full_name="Demo User",
            role=UserRole.USER,
        )
        db.add(user)
        logger.info("Seeded demo user account")
    db.commit()

    # Demo user gets Receipt OCR only
    receipt_ocr = db.scalar(select(Service).where(Service.code == "RECEIPT_OCR"))
    if settings.seed_user_password is not None and user is not None and receipt_ocr is not None:
        existing = db.scalar(
            select(License).where(
                License.user_id == user.id,
                License.service_id == receipt_ocr.id,
            )
        )
        if existing is None:
            db.add(
                License(
                    user_id=user.id,
                    service_id=receipt_ocr.id,
                    status=LicenseStatus.ACTIVE,
                )
            )
            logger.info("Seeded Receipt OCR license for demo user")
    db.commit()
