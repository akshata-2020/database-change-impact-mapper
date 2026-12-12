
import os
import re
import stat
import uuid
import shutil
import zipfile

from pathlib import Path, PurePosixPath

from fastapi import APIRouter, File, HTTPException, UploadFile

from analyzer.main import analyze_project


router = APIRouter(tags=["Project Upload"])

UPLOAD_ROOT = Path(
    os.getenv("UPLOAD_ROOT", "storage/uploads")
).resolve()

MAX_ARCHIVE_SIZE = 50 * 1024 * 1024
MAX_EXTRACTED_SIZE = 200 * 1024 * 1024
MAX_FILES = 5000
CHUNK_SIZE = 1024 * 1024


def safe_project_name(filename: str) -> str:
    name = Path(filename).stem

    name = re.sub(
        r"[^A-Za-z0-9._-]+",
        "-",
        name
    ).strip(".-_")

    return name or "uploaded-project"


def extract_zip_safely(zip_path: Path, destination: Path):
    destination.mkdir(parents=True, exist_ok=True)

    root = destination.resolve()

    with zipfile.ZipFile(zip_path, "r") as archive:

        entries = archive.infolist()

        if len(entries) > MAX_FILES:
            raise ValueError("ZIP contains too many files.")

        total_size = sum(
            entry.file_size
            for entry in entries
        )

        if total_size > MAX_EXTRACTED_SIZE:
            raise ValueError(
                "Extracted project exceeds the 200 MB limit."
            )

        for entry in entries:

            raw_name = entry.filename.replace("\\", "/")
            member_path = PurePosixPath(raw_name)

            if (
                not raw_name
                or raw_name.startswith("/")
                or ".." in member_path.parts
                or ":" in member_path.parts[0]
            ):
                raise ValueError("Unsafe ZIP entry detected.")

            mode = entry.external_attr >> 16

            if stat.S_ISLNK(mode):
                raise ValueError(
                    "Symbolic links are not allowed in uploaded ZIP files."
                )

            target = (root / Path(*member_path.parts)).resolve()

            if not target.is_relative_to(root):
                raise ValueError("ZIP path traversal detected.")

            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            written = 0

            with archive.open(entry, "r") as source:
                with target.open("wb") as output:

                    while True:
                        chunk = source.read(CHUNK_SIZE)

                        if not chunk:
                            break

                        written += len(chunk)

                        if written > entry.file_size:
                            raise ValueError(
                                "Invalid ZIP entry size."
                            )

                        output.write(chunk)

            if written != entry.file_size:
                raise ValueError(
                    "ZIP entry size validation failed."
                )


@router.post("/projects/upload")
def upload_project(
    file: UploadFile = File(...)
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Please select a ZIP file."
        )

    if Path(file.filename).suffix.lower() != ".zip":
        raise HTTPException(
            status_code=400,
            detail="Only ZIP project uploads are supported."
        )

    upload_id = uuid.uuid4().hex

    project_name = safe_project_name(file.filename)

    upload_folder = UPLOAD_ROOT / upload_id

    project_folder = upload_folder / project_name

    zip_path = upload_folder / "uploaded_project.zip"

    try:
        upload_folder.mkdir(
            parents=True,
            exist_ok=False
        )

        # Save the archive with a strict upload-size limit.
        total_bytes = 0

        with zip_path.open("wb") as output:

            while True:
                chunk = file.file.read(CHUNK_SIZE)

                if not chunk:
                    break

                total_bytes += len(chunk)

                if total_bytes > MAX_ARCHIVE_SIZE:
                    raise ValueError(
                        "ZIP upload exceeds the 50 MB limit."
                    )

                output.write(chunk)

        if total_bytes == 0:
            raise ValueError("Uploaded ZIP file is empty.")

        if not zipfile.is_zipfile(zip_path):
            raise ValueError("Uploaded file is not a valid ZIP archive.")

        # Extract only after validating the archive.
        extract_zip_safely(
            zip_path,
            project_folder
        )

        # The archive is no longer needed after extraction.
        zip_path.unlink(missing_ok=True)

        # Run the complete analysis pipeline.
        result = analyze_project(
            str(project_folder)
        )

        return {
            "status": "success",
            "message": "Project uploaded and analyzed successfully.",
            "project_id": result["project_id"],
            "analysis_id": result["analysis_id"],
            "project_name": result["project_name"],
            "summary": result["summary"],
            "report_files": result["report_files"],
        }

    except ValueError as error:
        shutil.rmtree(
            upload_folder,
            ignore_errors=True
        )

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except zipfile.BadZipFile:
        shutil.rmtree(
            upload_folder,
            ignore_errors=True
        )

        raise HTTPException(
            status_code=400,
            detail="The uploaded ZIP archive is corrupted."
        )

    except Exception as error:
        # Preserve extracted files if the analysis was already saved.
        # Before successful extraction, remove incomplete upload data.
        if not project_folder.exists():
            shutil.rmtree(
                upload_folder,
                ignore_errors=True
            )

        raise HTTPException(
            status_code=500,
            detail=f"Project analysis failed: {str(error)}"
        )

    finally:
        file.file.close()
