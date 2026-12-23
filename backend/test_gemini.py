
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv("GEMINI_MODEL")

if not api_key or api_key == "YOUR_ACTUAL_API_KEY":
    raise SystemExit("Gemini API key is missing. Check backend/.env")

if not model_name:
    raise SystemExit("Gemini model is missing. Check backend/.env")

client = genai.Client(api_key=api_key)

try:
    response = client.models.generate_content(
        model=model_name,
        contents="Reply with exactly: ChatPDF AI Gemini connection successful."
    )

    print("\nGemini response:")
    print(response.text)

except Exception as error:
    print("\nGemini connection failed:")
    print(type(error).__name__, str(error))

