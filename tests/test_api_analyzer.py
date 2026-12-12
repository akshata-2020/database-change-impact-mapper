
from analyzer.api_analyzer import (
    analyze_python_structure,
    trace_reachable_functions,
    build_function_index
)


def test_api_endpoint_detection(tmp_path):

    source = """
def get(path):
    def decorator(function):
        return function
    return decorator

@get("/users")
def get_users():
    return []
"""

    file_path = tmp_path / "routes.py"
    file_path.write_text(source, encoding="utf-8")

    functions, endpoints = analyze_python_structure(file_path)

    assert len(endpoints) == 1
    assert endpoints[0]["path"] == "/users"
    assert endpoints[0]["method"] == ["GET"]
    assert endpoints[0]["handler"] == "get_users"


def test_function_call_tracing():

    functions = [
        {
            "function": "get_user",
            "file": "routes.py",
            "calls": ["get_user_details"]
        },
        {
            "function": "get_user_details",
            "file": "services.py",
            "calls": ["find_user"]
        },
        {
            "function": "find_user",
            "file": "repository.py",
            "calls": []
        }
    ]

    index = build_function_index(functions)

    reachable = trace_reachable_functions(
        "get_user",
        index
    )

    assert "routes.py" in reachable
    assert "services.py" in reachable
    assert "repository.py" in reachable


def test_unresolved_function_does_not_crash():

    functions = [
        {
            "function": "get_user",
            "file": "routes.py",
            "calls": ["missing_function"]
        }
    ]

    index = build_function_index(functions)

    reachable = trace_reachable_functions(
        "get_user",
        index
    )

    assert reachable == ["routes.py"]
