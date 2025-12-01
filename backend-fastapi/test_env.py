from dotenv import load_dotenv
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

print("WEATHER:", os.getenv("WEATHER_API_KEY"))
print("GEMINI:", os.getenv("GEMINI_API_KEY"))
