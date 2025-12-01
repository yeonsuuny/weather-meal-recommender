from fastapi import FastAPI, Body
from fastapi.middleware.cors import CORSMiddleware
import requests
import datetime
import os
from dotenv import load_dotenv
import csv
import google.generativeai as genai


# --------------------------
# 0) 환경변수 로드 (.env 경로 명확히 지정)
# --------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH)

WEATHER_API_KEY = os.getenv("WEATHER_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

print("Loaded WEATHER_API_KEY:", WEATHER_API_KEY)
print("Loaded GEMINI_API_KEY:", GEMINI_API_KEY)


# --------------------------
# 1) Gemini 설정
# --------------------------
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("models/gemini-2.5-flash")


# --------------------------
# FastAPI App & CORS
# --------------------------
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------
# KNIME 결과 CSV(JSON처럼 생긴 파일) 읽기 함수
# --------------------------
def load_filtered_food():
    """
    KNIME CSV Writer가 저장한 filtered_food.json 파일 읽기
    - 실제로는 CSV 구조이므로 csv.DictReader로 읽어야 함
    """
    path = os.path.join(BASE_DIR, "dataset", "filtered_food.json")

    result = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # temperature는 숫자로 변환
                if "temperature" in row:
                    try:
                        row["temperature"] = int(row["temperature"])
                    except:
                        pass
                result.append(row)
    except FileNotFoundError:
        print("[WARNING] filtered_food.json 파일을 찾을 수 없습니다.")
        return []

    return result


# --------------------------
# 2) 기상청 기준 시간 계산
# --------------------------
def get_base_time():
    now = datetime.datetime.now()
    hour = now.hour

    # 단기예보 발표시간(고정)
    base_times = [23, 20, 17, 14, 11, 8, 5, 2]

    for bt in base_times:
        if hour >= bt:
            return now.strftime("%Y%m%d"), f"{bt:02}00"

    # 새벽 0~1시 → 전날 23시 사용
    yesterday = now - datetime.timedelta(days=1)
    return yesterday.strftime("%Y%m%d"), "2300"


# --------------------------
# 3) 날씨 데이터 API
# --------------------------
@app.get("/weather")
def get_weather(nx: int = 73, ny: int = 134):

    base_date, base_time = get_base_time()

    url = "http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
    params = {
        "serviceKey": WEATHER_API_KEY,
        "numOfRows": 1000,
        "pageNo": 1,
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny,
    }

    response = requests.get(url, params=params)
    print("REQUEST URL:", response.url)
    print("RAW WEATHER RESPONSE:", response.text)

    try:
        data = response.json()
    except:
        return {"error": "기상청 응답이 JSON이 아닙니다.", "raw": response.text}

    if "response" not in data:
        return {"error": "API 구조 오류", "raw": data}

    body = data["response"].get("body")
    if body is None:
        return {"error": "기상청 응답에 body 없음", "raw": data}

    items = body["items"]["item"]

    temp = None
    sky = None
    pty = None

    for item in items:
        if item["category"] == "TMP":
            temp = item["fcstValue"]
        elif item["category"] == "SKY":
            sky = {"1": "맑음", "3": "구름많음", "4": "흐림"}.get(item["fcstValue"], "기타")
        elif item["category"] == "PTY":
            pty = {
                "0": "없음",
                "1": "비",
                "2": "비/눈",
                "3": "눈",
                "5": "빗방울",
                "6": "빗방울눈날림",
                "7": "눈날림",
            }.get(item["fcstValue"], "기타")

    return {
        "temperature": temp,
        "sky": sky,
        "rain": pty,
        "base_time": base_time,
    }


# --------------------------
# 4) 최종 메뉴 추천 API (KNIME + Gemini)
# --------------------------
@app.post("/recommend")
def recommend_meal(payload: dict = Body(...)):

    temperature = payload.get("temperature")
    sky = payload.get("sky")
    rain = payload.get("rain")

    # 🔥 KNIME에서 필터링된 음식 데이터 불러오기
    knime_foods = load_filtered_food()

    # Gemini로 보낼 기본 prompt
    prompt = f"""
    너는 한국 음식을 추천하는 식사 추천 AI야.

    현재 날씨:
    - 기온: {temperature}℃
    - 하늘 상태: {sky}
    - 강수 형태: {rain}

    KNIME 필터링 결과(현재 날씨에 맞는 음식 후보):
    {knime_foods}

    위 음식 데이터 중에서 오늘 날씨에 가장 잘 맞는 메뉴 3개를 추천해줘.
    각 메뉴는 한 줄 설명과 함께 알려줘.
    """

    print("Sending prompt to Gemini...")

    try:
        response = model.generate_content(prompt)
    except Exception as e:
        return {"error": "Gemini 호출 실패", "detail": str(e)}

    return {
        "filtered_candidates": knime_foods,
        "recommendation": response.text,
    }
