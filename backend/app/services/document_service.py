
import re
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from docx import Document as WordDocument
from pypdf import PdfReader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings


BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BACKEND_DIR / settings.upload_dir

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150
READ_SIZE = 1024 * 1024


SECTION_HEADINGS = {
    "resume": {
        "skills": {
            "skills",
            "technical skills",
            "core skills",
            "technical expertise",
            "technologies",
            "tools and technologies"
        },
        "projects": {
            "projects",
            "academic projects",
            "key projects",
            "personal projects",
            "technical projects"
        },
        "experience": {
            "experience",
            "work experience",
            "professional experience",
            "internships",
            "employment history"
        },
        "education": {
            "education",
            "academic background",
            "educational qualifications"
        }
    },
    "job_description": {
        "skills": {
            "required skills",
            "technical skills",
            "required technical skills",
            "skills required",
            "technology requirements"
        },
        "responsibilities": {
            "responsibilities",
            "key responsibilities",
            "job responsibilities",
            "what you will do",
            "roles and responsibilities",
            "job duties"
        },
        "qualifications": {
            "qualifications",
            "required qualifications",
            "preferred qualifications",
            "requirements",
            "eligibility",
            "what we are looking for"
        }
    }
}


def get_upload_directory() -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return UPLOAD_DIR


def validate_document_filename(filename: str) -> str:
    if not filename:
        raise ValueError("A filename is required.")

    safe_name = Path(filename.replace("\\", "/")).name
    extension = Path(safe_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Unsupported file format. Upload PDF, DOCX or TXT."
        )

    return safe_name


async def save_uploaded_file(upload: UploadFile) -> dict:
    original_filename = validate_document_filename(
        upload.filename or ""
    )

    extension = Path(original_filename).suffix.lower()
    max_size = settings.max_upload_size_mb * 1024 * 1024

    document_id = str(uuid4())
    stored_filename = f"{document_id}{extension}"

    upload_path = get_upload_directory() / stored_filename
    total_size = 0

    try:
        with upload_path.open("wb") as destination:
            while True:
                content = await upload.read(READ_SIZE)

                if not content:
                    break

                total_size += len(content)

                if total_size > max_size:
                    raise ValueError(
                        f"File exceeds the "
                        f"{settings.max_upload_size_mb} MB limit."
                    )

                destination.write(content)

        if total_size == 0:
            raise ValueError("Uploaded file is empty.")

        return {
            "id": document_id,
            "original_filename": original_filename,
            "stored_filename": stored_filename,
            "file_path": str(upload_path),
            "file_size": total_size,
            "mime_type": upload.content_type
        }

    except Exception:
        upload_path.unlink(missing_ok=True)
        raise

    finally:
        await upload.close()


def clean_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")
    text = text.replace("\f", "\n")

    cleaned_lines = []

    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()

        if line:
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


def extract_pdf_text(file_path: Path) -> str:
    reader = PdfReader(str(file_path))

    if reader.is_encrypted:
        raise ValueError(
            "Password-protected PDFs are not supported."
        )

    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""

        if page_text.strip():
            pages.append(
                f"\n[Page {page_number}]\n{page_text}"
            )

    return "\n".join(pages)


def extract_docx_text(file_path: Path) -> str:
    document = WordDocument(str(file_path))
    sections = []

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            sections.append(paragraph.text)

    for table in document.tables:
        for row in table.rows:
            cells = [
                cell.text.strip()
                for cell in row.cells
                if cell.text.strip()
            ]

            if cells:
                sections.append(" | ".join(cells))

    return "\n".join(sections)


def extract_txt_text(file_path: Path) -> str:
    return file_path.read_text(
        encoding="utf-8-sig",
        errors="replace"
    )


def extract_text(file_path: str) -> str:
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(
            f"Document not found: {path.name}"
        )

    extension = path.suffix.lower()

    if extension == ".pdf":
        extracted = extract_pdf_text(path)

    elif extension == ".docx":
        extracted = extract_docx_text(path)

    elif extension == ".txt":
        extracted = extract_txt_text(path)

    else:
        raise ValueError(
            "Only PDF, DOCX and TXT files are supported."
        )

    extracted = clean_text(extracted)

    if not extracted:
        raise ValueError(
            "No readable text found. The PDF may be scanned "
            "or the document may be empty."
        )

    return extracted


def normalize_heading(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"^[\d\s.)\-•]+", "", value)
    value = value.rstrip(":")
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def detect_section_heading(
    line: str,
    document_type: str
) -> str | None:

    normalized = normalize_heading(line)

    if len(normalized) > 80:
        return None

    headings = SECTION_HEADINGS.get(document_type, {})

    for section, phrases in headings.items():
        if normalized in phrases:
            return section

    return None


def divide_into_sections(
    text: str,
    document_type: str
) -> list[dict]:

    sections = []
    current_section = "general"
    current_lines = []

    for line in text.splitlines():
        detected_section = detect_section_heading(
            line,
            document_type
        )

        if detected_section:
            if current_lines:
                sections.append({
                    "section": current_section,
                    "text": "\n".join(current_lines)
                })

            current_section = detected_section
            current_lines = [line]

        else:
            current_lines.append(line)

    if current_lines:
        sections.append({
            "section": current_section,
            "text": "\n".join(current_lines)
        })

    return [
        section
        for section in sections
        if section["text"].strip()
    ]


def split_into_chunks(
    text: str,
    document_id: str,
    document_type: str,
    filename: str
) -> list[Document]:

    if document_type not in {"resume", "job_description"}:
        raise ValueError(
            "Document type must be resume or job_description."
        )

    if not text.strip():
        raise ValueError(
            "Cannot create chunks from empty text."
        )

    sections = divide_into_sections(
        text,
        document_type
    )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
        add_start_index=True
    )

    all_chunks = []

    for section in sections:
        chunks = splitter.create_documents(
            texts=[section["text"]],
            metadatas=[{
                "document_id": document_id,
                "document_type": document_type,
                "filename": filename,
                "section": section["section"]
            }]
        )

        all_chunks.extend(chunks)

    for index, chunk in enumerate(all_chunks):
        chunk.metadata["chunk_index"] = index

    return all_chunks


def process_document(
    file_path: str,
    document_id: str,
    document_type: str,
    filename: str
) -> dict:

    extracted_text = extract_text(file_path)

    chunks = split_into_chunks(
        text=extracted_text,
        document_id=document_id,
        document_type=document_type,
        filename=filename
    )

    return {
        "document_id": document_id,
        "filename": filename,
        "document_type": document_type,
        "extracted_text": extracted_text,
        "character_count": len(extracted_text),
        "chunk_count": len(chunks),
        "chunks": chunks
    }


def delete_stored_file(stored_filename: str) -> bool:
    safe_name = Path(stored_filename).name
    file_path = get_upload_directory() / safe_name

    if file_path.exists():
        file_path.unlink()
        return True

    return False
