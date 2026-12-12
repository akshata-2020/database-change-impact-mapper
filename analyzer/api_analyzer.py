
import ast
from pathlib import Path


HTTP_METHODS = {
    "get": "GET",
    "post": "POST",
    "put": "PUT",
    "patch": "PATCH",
    "delete": "DELETE",
    "options": "OPTIONS",
    "head": "HEAD",
}


def normalize_path(path):
    return str(path).replace("\\", "/")


def get_decorator_name(decorator):
    """
    Returns the decorator name.

    Examples:
        @app.get("/users")       -> get
        @router.post("/users")   -> post
        @get("/users")           -> get
    """

    if isinstance(decorator, ast.Call):
        function = decorator.func

        if isinstance(function, ast.Attribute):
            return function.attr.lower()

        if isinstance(function, ast.Name):
            return function.id.lower()

    return None


def get_endpoint_path(decorator):
    """
    Extracts the route path from a decorator.
    """

    if not isinstance(decorator, ast.Call):
        return None

    # Example: @app.get("/users")
    if decorator.args:
        first_argument = decorator.args[0]

        if isinstance(first_argument, ast.Constant):
            if isinstance(first_argument.value, str):
                return first_argument.value

    # Example: @app.get(path="/users")
    for keyword in decorator.keywords:
        if keyword.arg in {"path", "rule"}:
            if isinstance(keyword.value, ast.Constant):
                if isinstance(keyword.value.value, str):
                    return keyword.value.value

    return None


def get_route_methods(decorator):
    """
    Detects HTTP methods.

    Examples:
        @app.get("/users") -> GET
        @app.route("/users", methods=["GET", "POST"])
    """

    decorator_name = get_decorator_name(decorator)

    if decorator_name in HTTP_METHODS:
        return [HTTP_METHODS[decorator_name]]

    if decorator_name in {"route", "api_route"}:

        for keyword in decorator.keywords:

            if keyword.arg == "methods":

                if isinstance(keyword.value, (ast.List, ast.Tuple)):

                    methods = []

                    for item in keyword.value.elts:
                        if isinstance(item, ast.Constant):
                            methods.append(str(item.value).upper())

                    return methods

    return []


def extract_function_calls(function_node):
    """
    Extracts function calls made inside a function.

    Example:
        get_user_details(user_id)
        repository.find_user(user_id)

    Returns:
        get_user_details
        find_user
    """

    calls = set()

    for node in ast.walk(function_node):

        if not isinstance(node, ast.Call):
            continue

        if isinstance(node.func, ast.Name):
            calls.add(node.func.id)

        elif isinstance(node.func, ast.Attribute):
            calls.add(node.func.attr)

    return sorted(calls)


def analyze_python_structure(file_path):
    """
    Extracts functions, their calls and API endpoints
    from a Python source file.
    """

    source_path = Path(file_path)

    try:
        source_text = source_path.read_text(encoding="utf-8")
        tree = ast.parse(source_text)

    except (SyntaxError, UnicodeDecodeError, OSError):
        return [], []

    functions = []
    endpoints = []

    for node in ast.walk(tree):

        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        function_name = node.name

        functions.append({
            "function": function_name,
            "file": normalize_path(source_path),
            "calls": extract_function_calls(node)
        })

        # Check whether this function is an API route handler.
        for decorator in node.decorator_list:

            methods = get_route_methods(decorator)
            route_path = get_endpoint_path(decorator)

            if not methods or not route_path:
                continue

            endpoints.append({
                "method": methods,
                "path": route_path,
                "handler": function_name,
                "file": normalize_path(source_path)
            })

    return functions, endpoints


def build_function_index(functions):
    """
    Builds a lookup index using function names.
    """

    index = {}

    for function in functions:
        name = function["function"]

        index.setdefault(name, []).append(function)

    return index


def trace_reachable_functions(
    starting_function,
    function_index,
    max_depth=10
):
    """
    Follows function calls across files.

    Uses a visited set to prevent infinite loops.
    """

    visited = set()
    reachable_files = set()

    queue = [(starting_function, 0)]

    while queue:

        current_name, depth = queue.pop(0)

        if current_name in visited:
            continue

        visited.add(current_name)

        definitions = function_index.get(current_name, [])

        for definition in definitions:

            reachable_files.add(definition["file"])

            if depth >= max_depth:
                continue

            for called_function in definition["calls"]:

                if called_function not in visited:
                    queue.append((called_function, depth + 1))

    return sorted(reachable_files)


def analyze_api_dependencies(files, dependency_report):
    """
    Detects API endpoints and connects them to database
    dependencies through reachable Python functions.
    """

    all_functions = []
    all_endpoints = []

    # 1. Analyze Python files.
    for file in files:

        if file["type"] != "python":
            continue

        file_path = file["path"]

        functions, endpoints = analyze_python_structure(file_path)

        all_functions.extend(functions)
        all_endpoints.extend(endpoints)

    # 2. Build function lookup index.
    function_index = build_function_index(all_functions)

    # 3. Match endpoint call chains with database dependencies.
    api_results = []

    for endpoint in all_endpoints:

        reachable_files = trace_reachable_functions(
            endpoint["handler"],
            function_index
        )

        matched_dependencies = []

        for dependency in dependency_report:

            dependency_file = normalize_path(dependency["file"])

            if dependency_file not in reachable_files:
                continue

            matched_dependencies.append({
                "source_file": dependency["file"],
                "table": dependency["table"],
                "used_columns": dependency.get("used_columns", []),
                "status": dependency.get("status", "UNKNOWN")
            })

        api_results.append({
            "method": endpoint["method"],
            "path": endpoint["path"],
            "handler": endpoint["handler"],
            "file": endpoint["file"],
            "reachable_files": reachable_files,
            "database_dependencies": matched_dependencies
        })

    return api_results


def print_api_report(api_results):

    print("\n" + "=" * 65)
    print("API ANALYSIS REPORT")
    print("=" * 65)

    if not api_results:
        print("No API endpoints detected.")
        return

    for index, api in enumerate(api_results, start=1):

        print(f"\nAPI Endpoint {index}")
        print("-" * 65)

        print("HTTP Method :", ", ".join(api["method"]))
        print("Endpoint    :", api["path"])
        print("Handler     :", api["handler"])
        print("Source File :", api["file"])

        print("\nReachable Source Files:")

        for source_file in api["reachable_files"]:
            print("  -", source_file)

        print("\nDatabase Dependencies:")

        if not api["database_dependencies"]:
            print("  None detected.")

        else:

            for dependency in api["database_dependencies"]:

                print(
                    f"  - {dependency['table']} "
                    f"({', '.join(dependency['used_columns'])})"
                )

                print(
                    f"    Source: {dependency['source_file']}"
                )

    print("\n" + "=" * 65)
    print("API ANALYSIS COMPLETED")
    print("=" * 65)
