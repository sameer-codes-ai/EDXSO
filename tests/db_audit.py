import json

from sqlalchemy import text

from app.database import engine

with engine.connect() as connection:
    connection.execute(text("SET TRANSACTION READ ONLY"))
    role = connection.execute(text("""
        SELECT rolname AS name, rolsuper AS superuser, rolcreatedb AS create_database,
               rolcreaterole AS create_role, rolbypassrls AS bypass_rls,
               has_schema_privilege(current_user, 'public', 'CREATE') AS create_in_public
        FROM pg_roles WHERE rolname = current_user
    """)).mappings().one()
    grants = {}
    for table in ("users", "jobs", "credit_transactions"):
        grants[table] = {}
        for permission in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE"):
            grants[table][permission] = connection.scalar(text("SELECT has_table_privilege(:table, :permission)"),
                                                           {"table": "public." + table, "permission": permission})

assert all(not value for key, value in role.items() if key != "name")
assert all(all(items[allowed] for allowed in ("SELECT", "INSERT", "UPDATE"))
           and not items["DELETE"] and not items["TRUNCATE"] for items in grants.values())
print(json.dumps({"runtime_role": dict(role), "effective_grants": grants}, indent=2))
