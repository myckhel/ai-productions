import json
from pathlib import Path

from pypdf import PdfReader


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def read_text(filename: str, fallback: str = "") -> str:
    file_path = DATA_DIR / filename
    if not file_path.exists():
        return fallback
    return file_path.read_text(encoding="utf-8").strip()


def read_facts() -> dict[str, object]:
    file_path = DATA_DIR / "facts.json"
    if not file_path.exists():
        return {}
    return json.loads(file_path.read_text(encoding="utf-8"))


def read_linkedin_pdf() -> str:
    file_path = DATA_DIR / "linkedin.pdf"
    if not file_path.exists():
        return "LinkedIn profile not available"

    try:
        reader = PdfReader(str(file_path))
        pages = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                pages.append(text)
        return "\n".join(pages).strip() or "LinkedIn profile not available"
    except Exception:
        return "LinkedIn profile not available"


linkedin = read_linkedin_pdf()
summary = read_text("summary.txt")
style = read_text("style.txt")
facts = read_facts()