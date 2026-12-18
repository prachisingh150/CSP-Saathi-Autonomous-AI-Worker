import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv


# ============================================================
# 1. LOAD ENVIRONMENT VARIABLES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE)


# ============================================================
# 2. DATABASE CONFIGURATION
# ============================================================

DB_NAME = os.getenv("POSTGRES_DB")

DB_USER = os.getenv("POSTGRES_USER")

DB_PASSWORD = os.getenv("POSTGRES_PASSWORD")

DB_HOST = os.getenv("POSTGRES_HOST")

DB_PORT = os.getenv("POSTGRES_PORT")


# ============================================================
# 3. VALIDATE DATABASE CONFIGURATION
# ============================================================

def validate_configuration():

    required_variables = {
        "POSTGRES_DB": DB_NAME,
        "POSTGRES_USER": DB_USER,
        "POSTGRES_PASSWORD": DB_PASSWORD,
        "POSTGRES_HOST": DB_HOST,
        "POSTGRES_PORT": DB_PORT
    }

    missing_variables = []

    for name, value in required_variables.items():

        if not value or not value.strip():

            missing_variables.append(name)

    if missing_variables:

        raise ValueError(
            "Missing environment variables: "
            + ", ".join(missing_variables)
        )

    if not DB_PORT.isdigit():

        raise ValueError(
            "Database port must be numeric."
        )

    if not 1 <= int(DB_PORT) <= 65535:

        raise ValueError(
            "Invalid database port."
        )


# ============================================================
# 4. CREATE DATABASE CONNECTION
# ============================================================

def get_connection():

    validate_configuration()

    connection = psycopg.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=int(DB_PORT),
        connect_timeout=10
    )

    return connection


# ============================================================
# 5. TEST DATABASE CONNECTION
# ============================================================

def test_connection():

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT
                    current_database(),
                    current_user,
                    version();
                """
            )

            result = cursor.fetchone()

            print("\n" + "=" * 60)

            print("CSP SAATHI - DATABASE CONNECTION")

            print("=" * 60)

            print(f"Database Name : {result[0]}")

            print(f"Database User : {result[1]}")

            print(f"Database Host : {DB_HOST}")

            print(f"Database Port : {DB_PORT}")

            print(f"PostgreSQL Version : {result[2]}")

            print("\nDatabase connected successfully.")

            print("=" * 60)


# ============================================================
# 6. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    try:

        test_connection()

    except ValueError as error:

        print(f"Configuration Error: {error}")

        raise SystemExit(1)

    except psycopg.Error as error:

        print(f"Database Connection Error: {error}")

        raise SystemExit(1)