
import ast
import json
from pathlib import Path
from html import escape


def make_node(node_id, label, node_type, impacted=False):
    return {
        "id": node_id,
        "label": label,
        "type": node_type,
        "impacted": impacted
    }


def add_edge(edges, source, target, relationship):
    edge = {
        "source": source,
        "target": target,
        "relationship": relationship
    }

    if edge not in edges:
        edges.append(edge)


def extract_python_symbols(file_path):
    """
    Extract classes, functions, methods, API routes
    and locally identifiable function calls.
    """

    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError, OSError):
        return [], [], []

    symbols = []
    endpoints = []
    calls = []

    def inspect_function(node, parent=None):

        if parent:
            symbol_name = f"{parent}.{node.name}"
        else:
            symbol_name = node.name

        symbol_id = f"symbol:{file_path}:{symbol_name}"

        symbols.append({
            "id": symbol_id,
            "name": symbol_name,
            "short_name": node.name,
            "kind": "function"
        })

        # Find API route decorators such as @app.get("/users")
        for decorator in node.decorator_list:

            if not isinstance(decorator, ast.Call):
                continue

            if not isinstance(decorator.func, ast.Attribute):
                continue

            method = decorator.func.attr.upper()

            if method not in {
                "GET", "POST", "PUT", "PATCH", "DELETE"
            }:
                continue

            if not decorator.args:
                continue

            route_arg = decorator.args[0]

            if not isinstance(route_arg, ast.Constant):
                continue

            if not isinstance(route_arg.value, str):
                continue

            route_path = route_arg.value

            endpoints.append({
                "id": f"endpoint:{file_path}:{method}:{route_path}",
                "name": f"{method} {route_path}",
                "handler_id": symbol_id
            })

        # Find calls to functions defined in the scanned project
        for child in ast.walk(node):

            if isinstance(child, ast.Call):

                if isinstance(child.func, ast.Name):
                    called_name = child.func.id

                elif isinstance(child.func, ast.Attribute):
                    called_name = child.func.attr

                else:
                    continue

                calls.append({
                    "caller_id": symbol_id,
                    "called_name": called_name
                })

    for node in ast.walk(tree):

        if isinstance(node, ast.ClassDef):

            class_id = f"symbol:{file_path}:{node.name}"

            symbols.append({
                "id": class_id,
                "name": node.name,
                "short_name": node.name,
                "kind": "class"
            })

            for child in node.body:

                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    inspect_function(child, node.name)

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):

            # Avoid separately processing methods already processed above
            if not any(
                isinstance(parent, ast.ClassDef)
                and node in parent.body
                for parent in ast.walk(tree)
            ):
                inspect_function(node)

    return symbols, endpoints, calls


def build_impact_graph(
    files,
    dependency_report,
    impact_results
):
    """Build graph nodes and relationships from analysis results."""

    nodes = {}
    edges = []

    impacted_files = set()
    impacted_columns = set()

    for result in impact_results:

        for file in result.get("impacted_files", []):
            impacted_files.add(str(file))

        table = result["table"].lower()

        for column in result.get("impacted_columns", []):
            impacted_columns.add(
                f"{table}.{column.lower()}"
            )

    # Create database column and source file relationships
    for dependency in dependency_report:

        file_path = str(dependency["file"])
        table_name = dependency["table"]

        file_id = f"file:{file_path}"

        if file_id not in nodes:
            nodes[file_id] = make_node(
                file_id,
                Path(file_path).name,
                "source_file",
                file_path in impacted_files
            )

        for column in dependency.get("used_columns", []):

            if column == "*":
                continue

            column_id = (
                f"column:{table_name.lower()}.{column.lower()}"
            )

            nodes[column_id] = make_node(
                column_id,
                f"{table_name}.{column}",
                "database_column",
                f"{table_name.lower()}.{column.lower()}"
                in impacted_columns
            )

            add_edge(
                edges,
                column_id,
                file_id,
                "used by"
            )

    # Extract classes, functions and endpoints from Python files
    all_symbols = []
    all_endpoints = []
    all_calls = []

    for file in files:

        if file["type"] not in {"python", "test"}:
            continue

        file_path = file["path"]

        file_id = f"file:{file_path}"

        if file_id not in nodes:
            nodes[file_id] = make_node(
                file_id,
                file_path.name,
                "source_file",
                str(file_path) in impacted_files
            )

        symbols, endpoints, calls = extract_python_symbols(file_path)

        for symbol in symbols:

            nodes[symbol["id"]] = make_node(
                symbol["id"],
                symbol["name"],
                symbol["kind"]
            )

            add_edge(
                edges,
                file_id,
                symbol["id"],
                "defines"
            )

            all_symbols.append(symbol)

        for endpoint in endpoints:

            nodes[endpoint["id"]] = make_node(
                endpoint["id"],
                endpoint["name"],
                "api_endpoint"
            )

            add_edge(
                edges,
                endpoint["handler_id"],
                endpoint["id"],
                "handles"
            )

            all_endpoints.append(endpoint)

        all_calls.extend(calls)

    # Connect identifiable function calls
    symbol_lookup = {}

    for symbol in all_symbols:

        symbol_lookup.setdefault(
            symbol["short_name"],
            []
        ).append(symbol["id"])

    for call in all_calls:

        matching_symbols = symbol_lookup.get(
            call["called_name"],
            []
        )

        for target_id in matching_symbols:

            if target_id != call["caller_id"]:
                add_edge(
                    edges,
                    call["caller_id"],
                    target_id,
                    "calls"
                )

    return {
        "nodes": list(nodes.values()),
        "edges": edges
    }


def enhance_impact_graph(
    
    graph_data,
    api_results,
    enhanced_impact_results
    
):
    """
    Connect API endpoints with their source dependencies
    and attach impact severity to affected graph nodes.
    """

    nodes = graph_data["nodes"]
    edges = graph_data["edges"]

    node_lookup = {
        node["id"]: node
        for node in nodes
    }

    def add_graph_node(node_id, label, node_type):
        if node_id not in node_lookup:
            node = make_node(node_id, label, node_type)
            node["severity"] = "INFO"
            nodes.append(node)
            node_lookup[node_id] = node

        return node_lookup[node_id]

    def normalize_api_key(method, path):
        return (
            str(method).upper().strip(),
            str(path).strip()
        )

    def extract_api_key(api):
        method = api.get("method", "")
        path = api.get("path", "")

        if not path:
            path = api.get("endpoint", "")

        if not method and isinstance(path, str) and " " in path:
            method, path = path.split(" ", 1)

        if method and path:
            return normalize_api_key(method, path)

        return None

    # Build a lookup of API impact and severity.
    impacted_api_severity = {}

    for impact in enhanced_impact_results:

        severity = str(
            impact.get("severity", "INFO")
        ).upper()

        impacted_files = {
            str(file)
            for file in impact.get("impacted_files", [])
        }

        for api in impact.get("impacted_apis", []):

            if isinstance(api, str):
                parts = api.split(" ", 1)

                if len(parts) == 2:
                    key = normalize_api_key(
                        parts[0],
                        parts[1]
                    )
                    impacted_api_severity[key] = severity

            elif isinstance(api, dict):
                key = extract_api_key(api)

                if key:
                    impacted_api_severity[key] = severity

    # Connect API endpoints to their reachable source files.
    for api in api_results:

        method = api.get("method", "GET")
        path = api.get("path", "")

        if isinstance(method, (list, tuple)):
            method = method[0] if method else "GET"

        method = str(method).upper().strip()
        path = str(path).strip()

        if not path:
            continue

        file_path = str(api.get("file", ""))

        endpoint_id = (
            f"endpoint:{file_path}:{method.upper()}:{path}"
        )

        endpoint_node = add_graph_node(
            endpoint_id,
            f"{method.upper()} {path}",
            "api_endpoint"
        )

        # Find the severity for this API.
        api_key = normalize_api_key(method, path)

        severity = impacted_api_severity.get(
            api_key,
            "INFO"
        )

        # Also detect potential impact through affected files.
        reachable_files = {
            str(file)
            for file in api.get("reachable_files", [])
        }

        if file_path:
            reachable_files.add(file_path)

        for impact in enhanced_impact_results:

            impacted_files = {
                str(file)
                for file in impact.get("impacted_files", [])
            }

            if reachable_files.intersection(impacted_files):

                candidate = str(
                    impact.get("severity", "INFO")
                ).upper()

                if candidate != "INFO":
                    severity = candidate
                    break

        endpoint_node["severity"] = severity

        if severity != "INFO":
            endpoint_node["impacted"] = True

        # Connect endpoint to its source files.
        for reachable_file in reachable_files:

            file_id = f"file:{reachable_file}"

            if file_id not in node_lookup:
                add_graph_node(
                    file_id,
                    Path(reachable_file).name,
                    "source_file"
                )

            add_edge(
                edges,
                endpoint_id,
                file_id,
                "depends on"
            )

    # Attach severity to existing impacted nodes.
    for node in nodes:

        if node.get("impacted") and "severity" not in node:
            node["severity"] = "INFO"

    # Make severity visible in the graph labels.
    for node in nodes:

        severity = node.get("severity", "INFO")

        if node.get("impacted") and severity != "INFO":

            original_label = node.get("label", "")

            suffix = f" [{severity}]"

            if not original_label.endswith(suffix):
                node["label"] = original_label + suffix

    return {
        "nodes": nodes,
        "edges": edges
    }



def generate_graph_html(graph_data, output_folder="reports"):
    """Generate a standalone HTML graph using SVG."""

    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    output_path = output_folder / "impact_graph.html"

    graph_json = json.dumps(
        graph_data,
        ensure_ascii=False
    ).replace("</", "<\\/")

    html_content = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>Database Impact Graph</title>

<style>
body {
    font-family: Arial, sans-serif;
    margin: 0;
    padding: 25px;
    background: #f3f5f9;
    color: #1e293b;
}

.container {
    max-width: 1500px;
    margin: auto;
    background: white;
    padding: 25px;
    border-radius: 12px;
}

h1 { color: #183153; }

.subtitle { color: #64748b; }

.legend {
    display: flex;
    gap: 18px;
    flex-wrap: wrap;
    margin: 20px 0;
    font-size: 13px;
}

.legend span { margin-right: 4px; }

.graph-area {
    width: 100%;
    overflow: auto;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    background: #fbfcfe;
}

svg {
    display: block;
    min-width: 1050px;
}

.edge {
    stroke: #94a3b8;
    stroke-width: 2;
    fill: none;
}

.node rect {
    stroke-width: 2;
    rx: 9;
}

.node text {
    font-size: 12px;
    fill: #1e293b;
}

.node .small {
    font-size: 10px;
    fill: #64748b;
}

.node.impacted rect {
    stroke: #dc2626;
    stroke-width: 3;
}

.node.impacted text {
    fill: #991b1b;
}

.column rect {
    fill: #fef2f2;
    stroke: #ef4444;
}

.source_file rect {
    fill: #eff6ff;
    stroke: #3b82f6;
}

.class rect, .function rect {
    fill: #f5f3ff;
    stroke: #8b5cf6;
}

.api_endpoint rect {
    fill: #ecfdf5;
    stroke: #10b981;
}

.footer {
    margin-top: 20px;
    color: #64748b;
    font-size: 12px;
}
</style>
</head>

<body>
<div class="container">

<h1>Database Change Impact Graph</h1>

<p class="subtitle">
Visual representation of database dependencies,
source symbols and detected API routes.
</p>

<div class="legend">
    <span>🔴 Database column</span>
    <span>🔵 Source file</span>
    <span>🟣 Class / Function</span>
    <span>🟢 API endpoint</span>
    <span>Red outline = Potential impact</span>
</div>

<div class="graph-area">
    <svg id="graph"></svg>
</div>

<p class="footer">
Generated by Database Change Impact Mapper.
Edges represent statically detected relationships,
not guaranteed runtime execution paths.
</p>

</div>

<script>
const graphData = GRAPH_DATA;

const svg = document.getElementById("graph");
const NS = "http://www.w3.org/2000/svg";

const layers = [
    "database_column",
    "source_file",
    "class",
    "function",
    "api_endpoint"
];

const xPositions = {
    database_column: 50,
    source_file: 320,
    class: 590,
    function: 590,
    api_endpoint: 880
};

const positions = {};
const nodeWidth = 205;
const nodeHeight = 58;
const verticalGap = 90;

let maxRows = 1;

layers.forEach(layer => {

    const layerNodes = graphData.nodes.filter(
        node => node.type === layer
    );

    layerNodes.forEach((node, index) => {

        positions[node.id] = {
            x: xPositions[layer],
            y: 65 + index * verticalGap
        };
    });

    maxRows = Math.max(maxRows, layerNodes.length);
});

const height = Math.max(350, 100 + maxRows * verticalGap);

svg.setAttribute("width", "1130");
svg.setAttribute("height", height);
svg.setAttribute("viewBox", `0 0 1130 ${height}`);

const defs = document.createElementNS(NS, "defs");

const marker = document.createElementNS(NS, "marker");
marker.setAttribute("id", "arrow");
marker.setAttribute("markerWidth", "10");
marker.setAttribute("markerHeight", "10");
marker.setAttribute("refX", "8");
marker.setAttribute("refY", "3");
marker.setAttribute("orient", "auto");

const arrowPath = document.createElementNS(NS, "path");
arrowPath.setAttribute("d", "M0,0 L0,6 L9,3 z");
arrowPath.setAttribute("fill", "#94a3b8");

marker.appendChild(arrowPath);
defs.appendChild(marker);
svg.appendChild(defs);

// Draw relationships first so that nodes appear above edges
graphData.edges.forEach(edge => {

    const source = positions[edge.source];
    const target = positions[edge.target];

    if (!source || !target) return;

    const line = document.createElementNS(NS, "path");

    const startX = source.x + nodeWidth;
    const startY = source.y + nodeHeight / 2;

    const endX = target.x;
    const endY = target.y + nodeHeight / 2;

    const middleX = (startX + endX) / 2;

    line.setAttribute(
        "d",
        `M ${startX} ${startY}
         C ${middleX} ${startY},
           ${middleX} ${endY},
           ${endX} ${endY}`
    );

    line.setAttribute("class", "edge");
    line.setAttribute("marker-end", "url(#arrow)");

    svg.appendChild(line);
});

// Draw nodes
graphData.nodes.forEach(node => {

    const position = positions[node.id];

    if (!position) return;

    const group = document.createElementNS(NS, "g");

    group.setAttribute(
        "class",
        `node ${node.type}${node.impacted ? " impacted" : ""}`
    );

    const rect = document.createElementNS(NS, "rect");

    rect.setAttribute("x", position.x);
    rect.setAttribute("y", position.y);
    rect.setAttribute("width", nodeWidth);
    rect.setAttribute("height", nodeHeight);

    group.appendChild(rect);

    const title = document.createElementNS(NS, "text");

    title.setAttribute("x", position.x + 12);
    title.setAttribute("y", position.y + 24);
    title.textContent = node.label;

    group.appendChild(title);

    const subtitle = document.createElementNS(NS, "text");

    subtitle.setAttribute("x", position.x + 12);
    subtitle.setAttribute("y", position.y + 42);
    subtitle.setAttribute("class", "small");

    subtitle.textContent = node.impacted
        ? "POTENTIAL IMPACT"
        : node.type.replace("_", " ").toUpperCase();

    group.appendChild(subtitle);

    svg.appendChild(group);
});

// Show empty state
if (graphData.nodes.length === 0) {

    const empty = document.createElementNS(NS, "text");

    empty.setAttribute("x", "50");
    empty.setAttribute("y", "100");
    empty.textContent = "No graph relationships detected.";

    svg.appendChild(empty);
}
</script>

</body>
</html>
"""

    html_content = html_content.replace(
        "GRAPH_DATA",
        graph_json
    )

    output_path.write_text(
        html_content,
        encoding="utf-8"
    )

    return output_path



def generate_impact_graph(
    files,
    dependency_report,
    impact_results,
    api_results=None,
    enhanced_impact_results=None
):
    """Build and generate the enhanced impact graph."""

    graph_data = build_impact_graph(
        files,
        dependency_report,
        impact_results
    )

    graph_data = enhance_impact_graph(
        graph_data,
        api_results or [],
        enhanced_impact_results or []
    )

    output_path = generate_graph_html(graph_data)

    print(f"Impact graph generated: {output_path}")

    return graph_data, output_path

