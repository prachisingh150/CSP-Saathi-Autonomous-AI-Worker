from pathlib import Path

import psycopg

from connection import get_connection


# ============================================================
# 1. CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

SCHEMA_FILE = BASE_DIR / "schema.sql"


EXPECTED_TABLES = {
    "customers",
    "services",
    "service_history",
    "service_requests",
    "business_goals",
    "operating_policies"
}


# ============================================================
# 2. LOAD SQL SCHEMA
# ============================================================

def load_schema():

    if not SCHEMA_FILE.exists():

        raise FileNotFoundError(
            f"Schema file not found: {SCHEMA_FILE}"
        )

    schema_sql = SCHEMA_FILE.read_text(
        encoding="utf-8-sig"
    )

    if not schema_sql.strip():

        raise ValueError(
            "Schema file is empty."
        )

    print("SQL schema loaded successfully.")

    return schema_sql


# ============================================================
# 3. VERIFY CREATED TABLES
# ============================================================

def verify_tables(cursor):

    cursor.execute(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_type = 'BASE TABLE'
        ORDER BY table_name;
        """
    )

    records = cursor.fetchall()

    available_tables = {
        row[0] for row in records
    }

    missing_tables = (
        EXPECTED_TABLES - available_tables
    )

    if missing_tables:

        raise ValueError(
            f"Missing tables: {sorted(missing_tables)}"
        )

    print("\nDatabase Table Verification:")

    for table_name in sorted(EXPECTED_TABLES):

        print(f"[PASS] {table_name}")

    print(
        f"\nTotal Required Tables: "
        f"{len(EXPECTED_TABLES)}"
    )


# ============================================================
# 4. INITIALIZE DATABASE
# ============================================================

def initialize_database():

    schema_sql = load_schema()

    with get_connection() as connection:

        with connection.cursor() as cursor:

            print("\nCreating database tables...")

            cursor.execute(
                "SET LOCAL search_path TO public;"
            )

            cursor.execute(schema_sql)

            print("SQL schema executed successfully.")

            verify_tables(cursor)

    print("\nDatabase initialized successfully.")


# ============================================================
# 5. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    print("\n" + "=" * 60)

    print("CSP SAATHI - DATABASE INITIALIZATION")

    print("=" * 60)

    try:

        initialize_database()

    except (
        OSError,
        ValueError,
        psycopg.Error
    ) as error:

        print(f"\nDatabase initialization failed: {error}")

        raise SystemExit(1)