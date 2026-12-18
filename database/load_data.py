import csv
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from database.connection import get_connection

from data.validate_policies import (
    load_policies,
    validate_all_policies,
    SIMULATION_DATE
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data" / "synthetic"


EXPECTED_COUNTS = {
    "customers": 500,
    "services": 5,
    "service_history": 7020,
    "service_requests": 100,
    "business_goals": 3,
    "operating_policies": 7
}


# ============================================================
# 2. DEFINE TABLE COLUMNS
# ============================================================

TABLE_COLUMNS = {

    "customers": [
        "customer_id",
        "customer_name",
        "preferred_language",
        "followup_consent"
    ],

    "services": [
        "service_id",
        "service_name",
        "commission"
    ],

    "service_history": [
        "history_id",
        "customer_id",
        "service_id",
        "service_date",
        "status",
        "commission",
        "period"
    ],

    "service_requests": [
        "request_id",
        "customer_id",
        "service_id",
        "request_date",
        "due_date",
        "resolved_date",
        "status"
    ],

    "business_goals": [
        "goal_id",
        "goal_name",
        "metric",
        "baseline_value",
        "target_value",
        "comparison",
        "unit",
        "start_date",
        "end_date",
        "required_improvement"
    ],

    "operating_policies": [
        "policy_id",
        "title",
        "version",
        "category",
        "status",
        "effective_date",
        "expiry_date",
        "approved_by",
        "description",
        "rules"
    ]
}


# ============================================================
# 3. READ CSV FILES
# ============================================================

def read_csv_records(table_name):

    file_path = DATA_DIR / f"{table_name}.csv"

    if not file_path.exists():

        raise FileNotFoundError(
            f"Dataset not found: {file_path}"
        )

    columns = TABLE_COLUMNS[table_name]

    records = []

    with open(
        file_path,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        if (
            reader.fieldnames is None
            or len(reader.fieldnames) != len(columns)
            or set(reader.fieldnames) != set(columns)
        ):

            raise ValueError(
                f"Unexpected columns in {file_path.name}. "
                f"Found: {reader.fieldnames}"
            )

        for row in reader:

            if None in row:

                raise ValueError(
                    f"Extra CSV fields in {file_path.name}"
                )

            values = []

            for column in columns:

                value = row[column]

                if value is None or value.strip() == "":

                    if (
                        table_name == "service_requests"
                        and column == "resolved_date"
                    ):

                        value = None

                    else:

                        raise ValueError(
                            f"Missing {column} in {file_path.name}"
                        )

                values.append(value)

            records.append(tuple(values))

    if len(records) != EXPECTED_COUNTS[table_name]:

        raise ValueError(
            f"Unexpected record count in {table_name}. "
            f"Found {len(records)}"
        )

    print(
        f"[READ] {table_name}: {len(records)} records"
    )

    return records


# ============================================================
# 4. READ AND VALIDATE OPERATING POLICIES
# ============================================================

def read_policy_records():

    policies = load_policies()

    validate_all_policies(
        policies,
        SIMULATION_DATE
    )

    records = []

    columns = TABLE_COLUMNS["operating_policies"]

    for policy in policies:

        values = []

        for column in columns:

            if column == "rules":

                values.append(
                    Jsonb(policy["rules"])
                )

            else:

                values.append(policy[column])

        records.append(tuple(values))

    if len(records) != EXPECTED_COUNTS["operating_policies"]:

        raise ValueError(
            "Unexpected number of operating policies."
        )

    print(
        f"[READ] operating_policies: {len(records)} records"
    )

    return records


# ============================================================
# 5. INSERT RECORDS SAFELY
# ============================================================

def insert_records(cursor, table_name, records):

    columns = TABLE_COLUMNS[table_name]

    table = sql.Identifier(table_name)

    staging = sql.Identifier(
        f"stage_{table_name}"
    )

    column_list = sql.SQL(", ").join(
        sql.Identifier(column)
        for column in columns
    )

    placeholders = sql.SQL(", ").join(
        sql.Placeholder()
        for _ in columns
    )

    # Create temporary staging table.

    create_stage_query = sql.SQL(
        """
        CREATE TEMP TABLE {}
        (
            LIKE {} INCLUDING DEFAULTS
            INCLUDING CONSTRAINTS
            INCLUDING INDEXES
        )
        ON COMMIT DROP
        """
    ).format(
        staging,
        table
    )

    cursor.execute(create_stage_query)

    # Load incoming records into staging table.

    staging_insert_query = sql.SQL(
        """
        INSERT INTO {} ({})
        VALUES ({})
        """
    ).format(
        staging,
        column_list,
        placeholders
    )

    cursor.executemany(
        staging_insert_query,
        records
    )

    # Insert into the actual PostgreSQL table.

    insert_query = sql.SQL(
        """
        INSERT INTO {} ({})
        SELECT {} FROM {}
        ON CONFLICT DO NOTHING
        """
    ).format(
        table,
        column_list,
        column_list,
        staging
    )

    cursor.execute(insert_query)

    inserted_count = cursor.rowcount

    # Check whether incoming records match stored records.

    verify_query = sql.SQL(
        """
        SELECT EXISTS (
            SELECT {} FROM {}
            EXCEPT
            SELECT {} FROM {}
        )
        """
    ).format(
        column_list,
        staging,
        column_list,
        table
    )

    cursor.execute(verify_query)

    conflict_found = cursor.fetchone()[0]

    if conflict_found:

        raise ValueError(
            f"Conflicting existing records in {table_name}. "
            "Database changes will be rolled back."
        )

    print(
        f"[LOAD] {table_name}: "
        f"{inserted_count} new records"
    )


# ============================================================
# 6. VERIFY TABLE RECORD COUNTS
# ============================================================

def verify_record_counts(cursor):

    print("\nVerifying database records...\n")

    total_records = 0

    for table_name, expected_count in EXPECTED_COUNTS.items():

        query = sql.SQL(
            "SELECT COUNT(*) FROM {}"
        ).format(
            sql.Identifier(table_name)
        )

        cursor.execute(query)

        actual_count = cursor.fetchone()[0]

        if actual_count != expected_count:

            raise ValueError(
                f"{table_name}: Expected {expected_count}, "
                f"found {actual_count}"
            )

        total_records += actual_count

        print(
            f"[PASS] {table_name}: {actual_count} records"
        )

    print(f"\nTotal Records: {total_records}")


# ============================================================
# 7. VERIFY SERVICE COMMISSIONS
# ============================================================

def verify_commissions(cursor):

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM service_history AS h

        JOIN services AS s
            ON h.service_id = s.service_id

        WHERE
            (
                h.status = 'COMPLETED'
                AND h.commission <> s.commission
            )

            OR

            (
                h.status = 'FAILED'
                AND h.commission <> 0
            );
        """
    )

    invalid_count = cursor.fetchone()[0]

    if invalid_count > 0:

        raise ValueError(
            f"Found {invalid_count} invalid commissions."
        )

    print("[PASS] Service commissions verified.")


# ============================================================
# 8. MAIN DATA INGESTION FUNCTION
# ============================================================

def load_data():

    datasets = {}

    # Read CSV files in dependency order.

    for table_name in [
        "customers",
        "services",
        "service_history",
        "service_requests",
        "business_goals"
    ]:

        datasets[table_name] = read_csv_records(
            table_name
        )

    # Read policy documents.

    datasets["operating_policies"] = read_policy_records()

    print("\nStarting PostgreSQL data ingestion...\n")

    with get_connection() as connection:

        with connection.cursor() as cursor:

            cursor.execute(
                "SET LOCAL search_path TO public;"
            )

            for table_name, records in datasets.items():

                insert_records(
                    cursor,
                    table_name,
                    records
                )

            verify_record_counts(cursor)

            verify_commissions(cursor)

    print("\nAll database changes committed successfully.")

    print("Data ingestion completed successfully.")


# ============================================================
# 9. MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    print("\n" + "=" * 60)

    print("CSP SAATHI - DATA INGESTION")

    print("=" * 60 + "\n")

    try:

        load_data()

    except (
        OSError,
        ValueError,
        KeyError,
        csv.Error,
        psycopg.Error
    ) as error:

        print(f"\n[ERROR] Data ingestion failed: {error}")

        raise SystemExit(1)