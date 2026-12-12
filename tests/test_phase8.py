
import json
import unittest
import tempfile

from pathlib import Path

from analyzer.sql_parser import (
    extract_create_tables,
    extract_alter_operations
)

from analyzer.source_analyzer import (
    extract_queries_from_text
)

from analyzer.dependency_mapper import (
    build_schema_catalog,
    map_dependencies
)

from analyzer.impact_analyzer import (
    analyze_change_impact
)

from analyzer.report_generator import (
    generate_report_data,
    save_json_report,
    generate_html_report
)


class TestDatabaseChangeImpactMapper(unittest.TestCase):

    # TEST 1: SQL CREATE TABLE extraction
    def test_create_table_extraction(self):

        sql = """
        CREATE TABLE users (
            id INTEGER,
            name VARCHAR(100),
            email VARCHAR(200)
        );
        """

        result = extract_create_tables(sql)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["table"], "users")

        columns = [
            column["name"]
            for column in result[0]["columns"]
        ]

        self.assertEqual(
            columns,
            ["id", "name", "email"]
        )

    # TEST 2: SQL ALTER operation extraction
    def test_alter_operation_extraction(self):

        sql = """
        ALTER TABLE users ADD COLUMN phone VARCHAR(15);
        ALTER TABLE users DROP COLUMN email;
        ALTER TABLE users RENAME COLUMN name TO full_name;
        """

        result = extract_alter_operations(sql)

        operations = [
            operation["operation"]
            for operation in result
        ]

        self.assertEqual(
            operations,
            [
                "ADD COLUMN",
                "DROP COLUMN",
                "RENAME COLUMN"
            ]
        )

    # TEST 3: Python source SQL extraction
    def test_source_query_extraction(self):

        source = '''
def find_user():
    query = """
        SELECT id, name, email
        FROM users
    """
    return query
'''

        result = extract_queries_from_text(source)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["table"], "users")

        self.assertEqual(
            result[0]["columns"],
            ["id", "name", "email"]
        )

    # TEST 4: Schema catalog construction
    def test_schema_catalog(self):

        sql_results = [
            {
                "create_tables": [
                    {
                        "table": "users",
                        "columns": [
                            {"name": "id", "type": "INTEGER"},
                            {"name": "name", "type": "VARCHAR(100)"}
                        ]
                    }
                ],
                "alter_operations": [
                    {
                        "table": "users",
                        "operation": "ADD COLUMN",
                        "column": "phone",
                        "type": "VARCHAR(15)"
                    }
                ]
            }
        ]

        schema = build_schema_catalog(sql_results)

        self.assertIn("users", schema)
        self.assertIn("id", schema["users"]["columns"])
        self.assertIn("phone", schema["users"]["columns"])

    # TEST 5: Dependency mapping
    def test_dependency_mapping(self):

        schema = {
            "users": {
                "table": "users",
                "columns": {
                    "id": {"name": "id", "type": "INTEGER"},
                    "email": {"name": "email", "type": "VARCHAR(200)"}
                }
            }
        }

        dependencies = [
            {
                "file": "user_repository.py",
                "table": "users",
                "columns": ["id", "email"]
            }
        ]

        result = map_dependencies(schema, dependencies)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "MAPPED")

    # TEST 6: Unknown column detection
    def test_unknown_column_detection(self):

        schema = {
            "users": {
                "table": "users",
                "columns": {
                    "id": {"name": "id", "type": "INTEGER"}
                }
            }
        }

        dependencies = [
            {
                "file": "user_repository.py",
                "table": "users",
                "columns": ["id", "address"]
            }
        ]

        result = map_dependencies(schema, dependencies)

        self.assertEqual(
            result[0]["status"],
            "UNKNOWN COLUMN"
        )

        self.assertEqual(
            result[0]["unknown_columns"],
            ["address"]
        )

    # TEST 7: Database change impact detection
    def test_drop_column_impact(self):

        operations = [
            {
                "table": "users",
                "operation": "DROP COLUMN",
                "column": "email"
            }
        ]

        dependencies = [
            {
                "file": "user_repository.py",
                "table": "users",
                "columns": ["id", "email"]
            }
        ]

        result = analyze_change_impact(
            operations,
            dependencies
        )

        self.assertEqual(
            result[0]["status"],
            "POTENTIAL IMPACT"
        )

        self.assertIn(
            "user_repository.py",
            result[0]["impacted_files"]
        )

    # TEST 8: JSON report generation
    def test_json_report_generation(self):

        report_data = {
            "report_title": "Database Change Impact Mapper",
            "project": "sample_project",
            "summary": {
                "total_files": 9
            }
        }

        with tempfile.TemporaryDirectory() as temp_dir:

            output_path = save_json_report(
                report_data,
                temp_dir
            )

            self.assertTrue(output_path.exists())

            with output_path.open(
                "r",
                encoding="utf-8"
            ) as file:

                loaded_data = json.load(file)

            self.assertEqual(
                loaded_data["project"],
                "sample_project"
            )

    # TEST 9: HTML report generation
    def test_html_report_generation(self):

        report_data = {
            "report_title": "Database Change Impact Mapper",
            "project": "sample_project",
            "generated_at": "2026-12-04T19:00:00+05:30",
            "summary": {
                "total_files": 9,
                "sql_files": 3
            },
            "dependency_report": [],
            "impact_report": []
        }

        with tempfile.TemporaryDirectory() as temp_dir:

            output_path = generate_html_report(
                report_data,
                temp_dir
            )

            self.assertTrue(output_path.exists())

            html_content = output_path.read_text(
                encoding="utf-8"
            )

            self.assertIn(
                "Database Change Impact Mapper",
                html_content
            )

            self.assertIn(
                "Project Summary",
                html_content
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
