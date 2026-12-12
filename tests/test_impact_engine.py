from analyzer.impact_engine import (
    enhance_impact_results,
    get_impacted_apis,
    calculate_severity,
)


def sample_api_results():
    return [
        {
            "method": ["GET"],
            "path": "/users/{user_id}",
            "handler": "get_user",
            "database_dependencies": [
                {
                    "source_file": "sample_project/app/repositories/user_repository.py",
                    "table": "users",
                    "used_columns": ["id", "name", "email"],
                }
            ],
        }
    ]


def test_detects_impacted_api():
    impact = {
        "table": "users",
        "operation": "RENAME COLUMN",
        "status": "POTENTIAL IMPACT",
        "impacted_files": [
            "sample_project/app/repositories/user_repository.py"
        ],
        "impacted_columns": ["email"],
    }

    result = get_impacted_apis(impact, sample_api_results())

    assert len(result) == 1
    assert result[0]["path"] == "/users/{user_id}"


def test_no_api_impact_for_unrelated_table():
    impact = {
        "table": "orders",
        "operation": "RENAME COLUMN",
        "impacted_files": [],
        "impacted_columns": ["amount"],
    }

    result = get_impacted_apis(impact, sample_api_results())

    assert result == []


def test_breaking_change_with_api_has_high_severity():
    impact = {
        "table": "users",
        "operation": "RENAME COLUMN",
        "impacted_files": ["user_repository.py"],
    }

    apis = sample_api_results()[0:1]

    assert calculate_severity(impact, apis) == "HIGH"


def test_enhanced_results_preserve_original():
    original = [
        {
            "table": "users",
            "operation": "RENAME COLUMN",
            "status": "POTENTIAL IMPACT",
            "impacted_files": [],
            "impacted_columns": ["email"],
        }
    ]

    enhanced = enhance_impact_results(
        original,
        sample_api_results()
    )

    assert "impacted_apis" not in original[0]
    assert "impacted_apis" in enhanced[0]
    assert enhanced[0]["api_impact_count"] == 1