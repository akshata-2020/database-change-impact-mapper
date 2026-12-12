import re
from pathlib import Path


def extract_migration_version(file_path: Path) -> int:
    match = re.search(r"[vV](\d+)", file_path.name)

    if not match:
        return 0

    return int(match.group(1))


def extract_migration_name(file_path: Path) -> str:
    name = file_path.stem

    name = re.sub(
        r"^[vV]\d+[_-]*",
        "",
        name
    )

    return name.replace("_", " ")


def build_migration_history(sql_files: list[dict]) -> list[dict]:
    migrations = []

    for file in sql_files:
        file_path = file["path"]

        migration = {
            "version": extract_migration_version(file_path),
            "name": extract_migration_name(file_path),
            "file": str(file_path),
            "size": file["size"],
        }

        migrations.append(migration)

    migrations.sort(key=lambda migration: migration["version"])

    return migrations