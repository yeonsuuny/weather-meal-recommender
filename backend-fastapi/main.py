from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Body
import requests
import datetime
import os
from dotenv import load_dotenv
import google.generativeai as genai

# --------------------------
# 0) 환경변수 로드
# --------------------------
load_dotenv()
WEATHER_API_KEY = os.getenv("WEATHER_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Gemini 설정
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

# FastAPI App
app = FastAPI()

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------
# 1) 기상청 기준시간 계산
# --------------------------
def get_base_time():
    now = datetime.datetime.now()
    hour = now.hour

    # 단기예보 발표시간(고정)
    base_times = [23, 20, 17, 14, 11, 8, 5, 2]

    for bt in base_times:
        if hour >= bt:
            return now.strftime("%Y%m%d"), f"{bt:02}00"

    # 새벽 0~1시는 전날 23시로 처리
    yesterday = now - datetime.timedelta(days=1)
    return yesterday.strftime("%Y%m%d"), "2300"


# --------------------------
# 2) 날씨 불러오기 API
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
    print("RAW RESPONSE:", response.text)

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
# 3) Gemini 메뉴 추천 API
# --------------------------
@app.post("/recommend")
def recommend_meal(payload: dict = Body(...)):

    temperature = payload.get("temperature")
    sky = payload.get("sky")
    rain = payload.get("rain")

    prompt = f"""
    너는 한국 음식을 추천하는 식사 추천 AI야.

    현재 날씨:
    - 기온: {temperature}℃
    - 하늘 상태: {sky}
    - 강수 형태: {rain}

    위 날씨를 고려하여 먹기 좋은 한국 음식 메뉴 3개를 추천해줘.
    각 메뉴는 한 줄 설명과 함께 알려줘.
    """

    response = model.generate_content(prompt)

    return {"recommendation": response.text}
