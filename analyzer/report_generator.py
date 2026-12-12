
import json
from datetime import datetime
from pathlib import Path
from html import escape


def generate_report_data(
    project_path,
    files,
    sql_results,
    migration_history,
    source_dependencies,
    dependency_report,
    impact_results
):
    """Prepare all project analysis results for report generation."""

    file_summary = {}

    for file in files:
        file_type = file["type"]
        file_summary[file_type] = file_summary.get(file_type, 0) + 1

    return {
        "report_title": "Database Change Impact Mapper",
        "generated_at": datetime.now().astimezone().isoformat(
            timespec="seconds"
        ),
        "project": str(project_path),
        "summary": {
            "total_files": len(files),
            "sql_files": len(sql_results),
            "migrations": len(migration_history),
            "detected_queries": len(source_dependencies),
            "mapped_dependencies": len(dependency_report),
            "detected_changes": len(impact_results),
            "potential_impacts": sum(
                1 for item in impact_results
                if item["status"] == "POTENTIAL IMPACT"
            )
        },
        "file_summary": file_summary,
        "migrations": migration_history,
        "source_dependencies": source_dependencies,
        "dependency_report": dependency_report,
        "impact_report": impact_results
    }


def save_json_report(report_data, output_folder):
    """Save analysis results as a JSON file."""

    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    output_path = output_folder / "impact_report.json"

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            report_data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    return output_path


def generate_html_report(report_data, output_folder):
    """Generate a readable HTML analysis report."""

    output_folder = Path(output_folder)
    output_folder.mkdir(parents=True, exist_ok=True)

    output_path = output_folder / "impact_report.html"

    summary = report_data["summary"]

    summary_rows = ""

    for label, value in summary.items():
        summary_rows += f"""
        <tr>
            <td>{escape(str(label.replace('_', ' ').title()))}</td>
            <td>{escape(str(value))}</td>
        </tr>
        """

    dependency_rows = ""

    for item in report_data["dependency_report"]:
        dependency_rows += f"""
        <tr>
            <td>{escape(str(item['file']))}</td>
            <td>{escape(str(item['table']))}</td>
            <td>{escape(str(item['status']))}</td>
            <td>{escape(', '.join(item['used_columns']))}</td>
            <td>{escape(', '.join(item['unknown_columns']))}</td>
        </tr>
        """

    impact_rows = ""

    for item in report_data["impact_report"]:
        impact_rows += f"""
        <tr>
            <td>{escape(str(item['table']))}</td>
            <td>{escape(str(item['operation']))}</td>
            <td>{escape(str(item['status']))}</td>
            <td>{escape(', '.join(item['impacted_files']))}</td>
            <td>{escape(', '.join(item['impacted_columns']))}</td>
        </tr>
        """

    if not dependency_rows:
        dependency_rows = """
        <tr><td colspan="5">No dependencies detected.</td></tr>
        """

    if not impact_rows:
        impact_rows = """
        <tr><td colspan="5">No database changes detected.</td></tr>
        """

    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">

        <title>Database Change Impact Report</title>

        <style>
            body {{
                font-family: Arial, sans-serif;
                background: #f4f6f9;
                color: #222;
                margin: 0;
                padding: 30px;
            }}

            .container {{
                max-width: 1100px;
                margin: auto;
                background: white;
                padding: 30px;
                border-radius: 10px;
            }}

            h1, h2 {{
                color: #183153;
            }}

            .info {{
                color: #666;
                margin-bottom: 25px;
            }}

            table {{
                width: 100%;
                border-collapse: collapse;
                margin-bottom: 30px;
            }}

            th, td {{
                padding: 12px;
                border: 1px solid #ddd;
                text-align: left;
                overflow-wrap: anywhere;
            }}

            th {{
                background: #183153;
                color: white;
            }}

            tr:nth-child(even) {{
                background: #f5f7fa;
            }}

            .footer {{
                margin-top: 30px;
                color: #777;
                font-size: 13px;
            }}
        </style>
    </head>

    <body>
        <div class="container">

            <h1>Database Change Impact Mapper</h1>

            <p class="info">
                Project: {escape(str(report_data['project']))}<br>
                Generated: {escape(str(report_data['generated_at']))}
            </p>

            <h2>Project Summary</h2>

            <table>
                <tr>
                    <th>Metric</th>
                    <th>Value</th>
                </tr>
                {summary_rows}
            </table>

            <h2>SQL-to-Code Dependency Report</h2>

            <table>
                <tr>
                    <th>Source File</th>
                    <th>Table</th>
                    <th>Status</th>
                    <th>Used Columns</th>
                    <th>Unknown Columns</th>
                </tr>
                {dependency_rows}
            </table>

            <h2>Database Change Impact Report</h2>

            <table>
                <tr>
                    <th>Table</th>
                    <th>Operation</th>
                    <th>Status</th>
                    <th>Potentially Affected Files</th>
                    <th>Affected Columns</th>
                </tr>
                {impact_rows}
            </table>

            <p class="footer">
                Generated automatically by Database Change Impact Mapper.
                Results identify potential dependencies and impacts.
            </p>

        </div>
    </body>
    </html>
    """

    output_path.write_text(html_content, encoding="utf-8")

    return output_path


def generate_reports(
    project_path,
    files,
    sql_results,
    migration_history,
    source_dependencies,
    dependency_report,
    impact_results
):
    """Generate both JSON and HTML reports."""

    report_data = generate_report_data(
        project_path,
        files,
        sql_results,
        migration_history,
        source_dependencies,
        dependency_report,
        impact_results
    )

    output_folder = Path("reports")

    json_path = save_json_report(
        report_data,
        output_folder
    )

    html_path = generate_html_report(
        report_data,
        output_folder
    )

    print("\n" + "=" * 65)
    print("REPORT GENERATION")
    print("=" * 65)

    print(f"JSON Report : {json_path}")
    print(f"HTML Report : {html_path}")

    print("\nREPORTS GENERATED SUCCESSFULLY")

    return json_path, html_path
