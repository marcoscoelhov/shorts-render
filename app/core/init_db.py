"""Database initialization script."""
from app.core.database import engine
from app.models.orm import Base
from app.core.config import get_settings


def init_db():
    """Create all tables."""
    settings = get_settings()
    print(f"Initializing database at {settings.database_url}")

    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully")


if __name__ == "__main__":
    init_db()