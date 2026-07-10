import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

# Load env
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BACKEND_DIR / ".env")

api_key = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

print("Listing models:")
try:
    for model in client.models.list():
        if 'generateContent' in model.supported_actions:
            print(f"Name: {model.name}")
except Exception as e:
    print(f"Error listing models: {e}")
