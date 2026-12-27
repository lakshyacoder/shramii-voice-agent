import os

# Set before app imports so a local .env cannot enable network calls in tests.
os.environ["GEMINI_API_KEY"] = ""
