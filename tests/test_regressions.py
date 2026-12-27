from unittest.mock import patch

import pytest

from app import faq
from app.graph import is_question
from app.main import run_persisted
from app.storage import InMemoryStore


@pytest.mark.parametrize("text,expected", [
    ("My fridge is not cooling, near City Mall", False),
    ("Do come at 11, AC is leaking", False),
    ("Do you repair cars?", True),
    ("kab aaoge", True),
])
def test_question_detection(text, expected):
    assert is_question(text) is expected


def test_do_not_call_blocks_the_next_call():
    store = InMemoryStore()
    for _ in range(2):
        result = run_persisted(True, "1", "Do not call me again", store, store)
    assert "not dialled" in result["reason"]
    assert len(store.call_responses) == 1


def test_model_says_not_found():
    with patch.dict("os.environ", {"GEMINI_API_KEY": "test"}), \
         patch.object(faq, "_generate", return_value="NOT_FOUND"):
        assert faq.answer("Do you repair cars?") == faq.NOT_FOUND
