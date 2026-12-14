from analyzer.source_analyzer import extract_queries_from_text
from analyzer.impact_analyzer import analyze_change_impact


def by_table(queries, table):
    return [q for q in queries if q["table"] == table]


def test_insert_columns_detected():
    result = extract_queries_from_text(
        'q = "INSERT INTO users (name, email) VALUES (%s, %s)"'
    )
    assert result == [
        {"query_type": "INSERT", "table": "users",
         "columns": ["name", "email"]}
    ]


def test_update_set_and_where_columns_detected():
    result = extract_queries_from_text(
        'q = "UPDATE users SET email = %s WHERE id = %s"'
    )
    assert result[0]["query_type"] == "UPDATE"
    assert result[0]["columns"] == ["email", "id"]


def test_delete_where_column_detected():
    result = extract_queries_from_text(
        'q = "DELETE FROM users WHERE email = %s"'
    )
    assert result[0]["query_type"] == "DELETE"
    assert result[0]["columns"] == ["email"]


def test_join_with_aliases_is_split_per_table():
    source = (
        'q = "SELECT u.name, o.amount FROM users u '
        'JOIN orders o ON o.user_id = u.id WHERE u.email = %s"'
    )
    result = extract_queries_from_text(source)

    users = by_table(result, "users")[0]["columns"]
    orders = by_table(result, "orders")[0]["columns"]

    assert set(users) == {"name", "id", "email"}
    assert set(orders) == {"amount", "user_id"}


def test_fstring_query_is_detected():
    result = extract_queries_from_text(
        'q = f"SELECT email FROM users WHERE id = {user_id}"'
    )
    assert result[0]["table"] == "users"
    assert "email" in result[0]["columns"]


def test_select_star_and_count_star():
    star = extract_queries_from_text('q = "SELECT * FROM users"')
    count = extract_queries_from_text(
        'q = "SELECT COUNT(*) FROM orders WHERE user_id = :uid"'
    )
    assert star[0]["columns"] == ["*"]
    assert count[0]["columns"] == ["user_id"]


def test_cte_is_not_reported_as_a_table():
    result = extract_queries_from_text(
        'q = "WITH t AS (SELECT id, email FROM users) SELECT id FROM t"'
    )
    assert [q["table"] for q in result] == ["users"]


def test_normal_text_is_ignored():
    assert extract_queries_from_text(
        'msg = "Select your favourite colour"'
    ) == []


def test_dropping_a_column_flags_update_queries():
    """The bug that motivated this rewrite."""
    queries = extract_queries_from_text(
        'q = "UPDATE users SET email = %s WHERE id = %s"'
    )
    dependencies = [{**q, "file": "app/repo.py"} for q in queries]

    impact = analyze_change_impact(
        [{"table": "users", "operation": "DROP COLUMN", "column": "email"}],
        dependencies,
    )

    assert impact[0]["status"] == "POTENTIAL IMPACT"
    assert impact[0]["impacted_files"] == ["app/repo.py"]