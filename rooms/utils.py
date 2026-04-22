from django.db import connection
from django.db.utils import OperationalError, ProgrammingError

from .models import Room


def room_table_ready():
    try:
        return Room._meta.db_table in connection.introspection.table_names()
    except (OperationalError, ProgrammingError):
        return False
