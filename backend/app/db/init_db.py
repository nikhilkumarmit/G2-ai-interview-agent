from sqlalchemy import text

from app.db.base import Base
from app.db.session import engine
from app import models


def initialize_database():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        print("PostgreSQL connection successful.")

        Base.metadata.create_all(bind=engine)

        print("Database tables created successfully.")
        print("Registered tables:")

        for table_name in Base.metadata.tables:
            print(f"- {table_name}")

    except Exception as error:
        print(f"Database initialization failed: {error}")
        raise

    finally:
        engine.dispose()


if __name__ == "__main__":
    initialize_database()