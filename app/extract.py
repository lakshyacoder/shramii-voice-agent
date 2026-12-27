"""Extract visit details with Gemini, with a safe offline rule fallback."""
import os
import re

from pydantic import BaseModel, ConfigDict, Field

try:
    from dotenv import load_dotenv
except ImportError:  # Allows the offline test suite to run before dependencies are installed.
    def load_dotenv() -> bool:
        return False


load_dotenv()


class Extraction(BaseModel):
    """The only fields the detail extractor may return."""

    model_config = ConfigDict(extra="forbid")

    problem: str | None = Field(description="Repair problem the customer describes, or null.")
    landmark: str | None = Field(description="Address landmark the customer gives, or null.")
    slot: str | None = Field(description="Preferred time slot exactly as said, or null.")
    language: str = Field(description="Primary reply language: English, Hindi, mixed, or unknown.")
    confidence: float = Field(ge=0, le=1, description="Confidence in the extracted details, from 0 to 1.")
    urgent: bool = Field(description="Whether the reply mentions an immediate safety risk.")
    do_not_call: bool = Field(description="Whether the customer asks not to be called.")
    not_home: bool = Field(description="Whether the customer says they will not be home.")
    asks_cost: bool = Field(description="Whether the customer asks about repair cost.")
    vague_time: bool = Field(description="Whether the preferred time is unclear.")


EXTRACTION_PROMPT = """Extract repair-visit details from the customer reply.
Return only the schema values. Do not decide whether to book, cancel, reschedule,
or route the customer. Use null when problem, landmark, or slot is absent. The
application, not you, makes every safety and scheduling decision."""


def _rule_flags(text: str) -> dict[str, bool | str | float | None]:
    """Offline extraction used when Gemini is unavailable or rejects a response."""
    lowered = text.lower()
    slot = re.search(r"\b(09-11|11-13|14-16|16-18)\b", lowered)
    return {
        "problem": None,
        "landmark": None,
        "slot": slot.group(1) if slot else None,
        "language": "Hindi" if re.search(r"\b(ghar|nahi|kitna|jal)\b", lowered) else "English",
        "confidence": 0.0,
        "urgent": bool(re.search(r"burning|smoke|spark|shock|gas leak|jal", lowered)),
        "do_not_call": bool(re.search(r"(do not|don't) call|call mat", lowered)),
        "not_home": bool(re.search(r"not be home|won't be home|ghar (par )?nahi", lowered)),
        "asks_cost": bool(re.search(r"how much|cost|price|kitna", lowered)),
        "vague_time": bool(re.search(r"maybe|sometime|after lunch|shayad", lowered)),
    }


def _extract_with_gemini(text: str, api_key: str) -> Extraction:
    """Call Gemini only after a key is present, keeping imports optional for tests."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    model = ChatGoogleGenerativeAI(model="gemini-2.5-flash", google_api_key=api_key)
    structured_model = model.with_structured_output(Extraction, method="json_schema")
    return structured_model.invoke([
        ("system", EXTRACTION_PROMPT),
        ("human", text),
    ])


def extract(text: str) -> dict:
    """Return schema-shaped details, never letting a model failure block the call flow."""
    fallback = _rule_flags(text)
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return fallback

    try:
        details = _extract_with_gemini(text, api_key).model_dump()
    except Exception:
        return fallback

    # Safety and consent checks are deterministic, even when Gemini is available.
    details["urgent"] = fallback["urgent"]
    details["do_not_call"] = fallback["do_not_call"]
    return details
