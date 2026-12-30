
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy database models.

    Future database models will inherit from this class
    so SQLAlchemy can register their table definitions.
    """

    pass
