from pathlib import Path


IGNORED_DIRECTORIES = {
    ".git",
    ".venv",
    "__pycache__",
    "node_modules",
}


def classify_file(file_path: Path) -> str:
    name = file_path.name.lower()

    if name.endswith(".sql"):
        return "sql"

    if name.endswith(".py"):
        if name.startswith("test_") or name.endswith("_test.py"):
            return "test"

        return "python"

    if name in {
        "requirements.txt",
        "pyproject.toml",
        ".env.example",
    }:
        return "config"

    if name.endswith(".md"):
        return "documentation"

    return "other"


def scan_project(project_path: str) -> list[dict]:
    root = Path(project_path)

    if not root.exists():
        raise FileNotFoundError(
            f"Project does not exist: {project_path}"
        )

    if not root.is_dir():
        raise NotADirectoryError(
            f"Provided path is not a directory: {project_path}"
        )

    files = []

    for path in root.rglob("*"):

        if not path.is_file():
            continue

        if any(
            ignored in path.parts
            for ignored in IGNORED_DIRECTORIES
        ):
            continue

        files.append({
            "path": path,
            "type": classify_file(path),
            "size": path.stat().st_size,
        })

    return files