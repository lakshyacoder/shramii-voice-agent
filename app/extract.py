"""Placeholder rule-based extractor. Task 1 swaps in the LLM."""
import re

def extract(text):
    t = text.lower()
    slot = re.search(r"\b(09-11|11-13|14-16|16-18)\b", t)
    return {
        "urgent": bool(re.search(r"burning|smoke|spark|shock|gas leak|jal", t)),
        "do_not_call": bool(re.search(r"(do not|don't) call|call mat", t)),
        "not_home": bool(re.search(r"not be home|won't be home|ghar (par )?nahi", t)),
        "asks_cost": bool(re.search(r"how much|cost|price|kitna", t)),
        "vague_time": bool(re.search(r"maybe|sometime|after lunch|shayad", t)),
        "slot": slot.group(1) if slot else None,
    }
