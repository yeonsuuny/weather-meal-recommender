import streamlit as st
import requests

st.set_page_config(page_title="날씨 기반 식사 추천 AI", layout="centered")

# 🔥 세션 상태 초기화 (weather_info 유지용)
if "weather_info" not in st.session_state:
    st.session_state["weather_info"] = None

st.title("🌤️ 날씨 기반 식사 추천 AI")
st.write("기상청 API로 현재 날씨를 확인하고, 날씨에 맞는 메뉴를 추천해줍니다.")

API_URL = "http://127.0.0.1:8000"

region_to_xy = {
    "서울": (60, 127),
    "춘천": (73, 134),
    "대전": (67, 100),
    "대구": (89, 90),
    "부산": (98, 76),
    "광주": (58, 74),
    "제주": (52, 38),
}

# --------------------------
# 1) 지역 선택
# --------------------------
st.subheader("1️⃣ 지역 선택")
region = st.selectbox("지역을 선택하세요:", list(region_to_xy.keys()))
nx, ny = region_to_xy[region]

# --------------------------
# 2) 현재 날씨 불러오기
# --------------------------
st.subheader("2️⃣ 현재 날씨 불러오기")

if st.button("현재 날씨 확인하기"):
    try:
        res = requests.get(f"{API_URL}/weather", params={"nx": nx, "ny": ny})
        st.session_state["weather_info"] = res.json()

        weather = st.session_state["weather_info"]

        if "temperature" in weather:
            st.success(f"🌡 기온: {weather['temperature']}℃")
            st.write(f"☁ 하늘 상태: {weather['sky']}")
            st.write(f"🌧 강수 형태: {weather['rain']}")
        else:
            st.error("날씨 정보를 가져오지 못했습니다.")
            st.json(weather)

    except Exception as e:
        st.error("FastAPI 서버와 연결할 수 없습니다.")
        st.write(e)

# --------------------------
# 3) 메뉴 추천
# --------------------------
st.subheader("3️⃣ 메뉴 추천받기")

if st.button("추천하기"):
    weather = st.session_state["weather_info"]

    if weather is None:
        st.error("먼저 '현재 날씨 확인하기' 버튼을 눌러주세요!")
    else:
        try:
            res = requests.post(f"{API_URL}/recommend", json=weather)
            data = res.json()

            if "recommendation" in data:
                st.success("🍽 식사 추천 결과:")
                st.write(data["recommendation"])
            else:
                st.error("추천 정보를 받아오지 못했습니다.")
                st.json(data)

        except Exception as e:
            st.error("FastAPI 서버와 연결할 수 없습니다.")
            st.write(e)

st.divider()
st.caption("Made with Streamlit • FastAPI • KMA API • Gemini")
