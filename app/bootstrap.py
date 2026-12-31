import os

from psycopg2 import sql

from app import models
from app.database import Base, engine


def provision() -> None:
    account = os.environ["POSTGRES_APP_USER"]
    password = os.environ["POSTGRES_APP_PASSWORD"]
    if not password or account == engine.url.username:
        raise ValueError("Configure a distinct application database role and password")
    role = sql.Identifier(account)
    with engine.begin() as connection:
        with connection.connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(250314)")
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (account,))
            if not cursor.fetchone():
                cursor.execute(sql.SQL("CREATE ROLE {} LOGIN").format(role))
            cursor.execute(sql.SQL("ALTER ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                                   "NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD %s").format(role), (password,))
            cursor.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(engine.url.database), role))
            cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        Base.metadata.create_all(bind=connection)
        with connection.connection.cursor() as cursor:
            cursor.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE ON TABLE public.users, public.jobs, "
                                   "public.credit_transactions TO {}").format(role))


if __name__ == "__main__":
    provision()
