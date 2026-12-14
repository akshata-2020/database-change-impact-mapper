from analyzer.sql_parser import (
    extract_alter_operations,
    extract_create_tables,
)


def test_create_table_with_if_not_exists_and_schema_prefix():
    sql = """
    CREATE TABLE IF NOT EXISTS public.orders (
        id SERIAL PRIMARY KEY,
        user_id INTEGER REFERENCES users(id),
        amount NUMERIC(10, 2) NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );
    """
    tables = extract_create_tables(sql)

    assert len(tables) == 1
    assert tables[0]["table"] == "orders"
    assert [c["name"] for c in tables[0]["columns"]] == [
        "id", "user_id", "amount"
    ]


def test_drop_column_if_exists_returns_real_column_name():
    ops = extract_alter_operations(
        "ALTER TABLE users DROP COLUMN IF EXISTS email;"
    )
    assert ops == [
        {"table": "users", "operation": "DROP COLUMN", "column": "email"}
    ]


def test_multiple_add_columns_in_one_statement():
    ops = extract_alter_operations(
        "ALTER TABLE users ADD COLUMN age INT, ADD COLUMN city TEXT;"
    )
    assert [o["column"] for o in ops] == ["age", "city"]


def test_rename_column():
    ops = extract_alter_operations(
        "ALTER TABLE users RENAME COLUMN email TO contact_email;"
    )
    assert ops[0]["operation"] == "RENAME COLUMN"
    assert ops[0]["old_column"] == "email"
    assert ops[0]["new_column"] == "contact_email"


def test_drop_table_and_rename_table_and_type_change():
    ops = extract_alter_operations("""
        DROP TABLE orders;
        ALTER TABLE users RENAME TO customers;
        ALTER TABLE users ALTER COLUMN name TYPE TEXT;
    """)
    assert [o["operation"] for o in ops] == [
        "DROP TABLE", "RENAME TABLE", "ALTER COLUMN TYPE"
    ]


def test_invalid_sql_does_not_crash():
    assert extract_create_tables("CREATE TABLE ((( nonsense") == []
    assert extract_alter_operations("ALTER TABLE ;;; ???") == []