from dotenv import load_dotenv
import os

load_dotenv()

print("WEATHER:", os.getenv("WEATHER_API_KEY"))
