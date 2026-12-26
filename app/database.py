import os
import psycopg
from psycopg.rows import dict_row
from pathlib import Path

PASSWORD_FILE = Path("/run/secrets/db_app_password")

def get_connection():
    password = PASSWORD_FILE.read_bytes().decode("utf-8")

    if not password:
        raise RuntimeError("Database credential is empty")

    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=5432,
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=5,
        row_factory=dict_row,
    )
