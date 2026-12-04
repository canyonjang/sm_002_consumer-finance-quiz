import streamlit as st
from supabase import create_client, Client
import pandas as pd
from datetime import datetime, timedelta, timezone

# ---------------------------------------------------------
# 1. 과목 및 설정
# ---------------------------------------------------------
SUBJECT_NAME = "소비자재무설계2_002 퀴즈"
CURRENT_WEEK = "14주차"
ADMIN_PASSWORD = st.secrets["ADMIN_PASSWORD"]

TABLE_NAME = "sm002_quiz_results"

QUIZ_DATA = [
    {"q": "1. 현재의 자아와 미래의 자아가 비슷할 가능성이 커지려면 세월이 흘러도 (_________)인 특성이 달라지지 않아야 한다.", "a": "도덕적"},
    {"q": "2. 도덕적 신념 연구에서 실험 참가자들은, (________) 도덕 신념이나 선호 변화는 정체성에 덜 영향을 준다고 인식하였다.", "a": "논쟁적"},
    {"q": "3. 인간의 기대 수명이 증가했지만 저축률은 증가하지 않았다. 이는 사람들이 현재의 보상은 과대평가하고, 미래의 보상은 과소평가하는 (______)할인 현상 때문일 수 있다.", "a": "시간"},
    {"q": "4. 측두두정이랑(pTPJ)을 억제하면, 타인의 관점(perspective-taking)에서 더 많은 오류가 발생하고 (____________) 편향이 증가한다.", "a": "자기중심적"},
    {"q": "5. 현재의 감정을 미래의 자아에 과도하게 투영하려는 태도는?(한글만 적으세요)", "a": "투사편향"},
    {"q": "6. 사람들이 과거 10년간 경험한 자신의 변화는 크게 인식하면서, 앞으로의 10년 변화는 과소 예측하는 심리 현상은 End of (__________) Illusion이다.", "a": "history"},
    {"q": "7. 미래 자아 연속성(future self-continuity)을 향상시키기 위해 고안된 "Future You"라는 대화형 디지털 채팅 개입은, 미래 자아와 대화 및 상담을 통해 (_______________)감소, 미래 계획 구체화라는 효과를 만들어냈다.", "a": "불안감"},
]


NUM_QUESTIONS = len(QUIZ_DATA)

st.set_page_config(page_title=SUBJECT_NAME, layout="wide")


@st.cache_resource
def init_connection() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]   # publishable key
    return create_client(url, key)


try:
    supabase = init_connection()
except Exception:
    st.error(
        "Supabase 연결 설정이 필요합니다. "
        "Streamlit Secrets에 SUPABASE_URL, SUPABASE_KEY, ADMIN_PASSWORD를 등록해 주세요."
    )
    st.stop()


def normalize_answer(text: str) -> set[str]:
    if text is None:
        return set()

    return {
        part.replace(" ", "").strip().lower()
        for part in str(text).split(",")
        if part.strip()
    }


def get_week_submissions():
    response = (
        supabase.table(TABLE_NAME)
        .select("*")
        .eq("주차", CURRENT_WEEK)
        .order("제출시간")
        .execute()
    )
    return pd.DataFrame(response.data)


if "submitted_on_this_device" not in st.session_state:
    st.session_state.submitted_on_this_device = False

if "last_submission_message" not in st.session_state:
    st.session_state.last_submission_message = ""


st.title(f"📊 {SUBJECT_NAME}")

tab1, tab2, tab3 = st.tabs(
    ["✍️ 퀴즈 제출", "🖥️ 제출자 명단 확인", "🔐 성적 분석(교수용)"]
)


# ---------------------------------------------------------
# TAB 1. 학생 제출
# ---------------------------------------------------------
with tab1:
    st.header("답안지")

    if st.session_state.submitted_on_this_device:
        if st.session_state.last_submission_message:
            st.success(st.session_state.last_submission_message)
        st.warning("⚠️ 이 기기에서 제출이 완료되었습니다.")
    else:
        with st.form("quiz_form", clear_on_submit=True):
            col1, col2 = st.columns(2)

            with col1:
                name = st.text_input("이름", placeholder="이름")

            with col2:
                student_id = st.text_input("학번", placeholder="학번")

            st.divider()

            user_responses = []

            for i, item in enumerate(QUIZ_DATA):
                st.markdown(f"**{item['q']}**")
                ans = st.text_input(f"{i + 1}번 답안", key=f"q{i}")
                user_responses.append(ans)

            submitted = st.form_submit_button("답안 제출하기")

            if submitted:
                name = name.strip()
                student_id = student_id.strip()

                if not name or not student_id:
                    st.error("이름과 학번을 입력해 주세요.")
                else:
                    try:
                        existing_data = (
                            supabase.table(TABLE_NAME)
                            .select("id")
                            .eq("주차", CURRENT_WEEK)
                            .eq("학번", student_id)
                            .limit(1)
                            .execute()
                        )

                        if existing_data.data:
                            st.error(f"❌ {name} 학생은 이미 제출했습니다.")
                        else:
                            kst = timezone(timedelta(hours=9))
                            now_time = datetime.now(kst).isoformat()

                            row_dict = {
                                "주차": CURRENT_WEEK,
                                "제출시간": now_time,
                                "이름": name,
                                "학번": student_id,
                            }

                            total_correct = 0

                            for i, item in enumerate(QUIZ_DATA, start=1):
                                correct_set = normalize_answer(item["a"])
                                user_set = normalize_answer(user_responses[i - 1])

                                is_correct = correct_set == user_set

                                if is_correct:
                                    total_correct += 1

                                row_dict[f"q{i}_답"] = user_responses[i - 1]
                                row_dict[f"q{i}_결과"] = "O" if is_correct else "X"

                            row_dict["총점"] = total_correct

                            supabase.table(TABLE_NAME).insert(row_dict).execute()

                            st.session_state.submitted_on_this_device = True
                            st.session_state.last_submission_message = (
                                f"{name} 학생, 제출 성공! ({total_correct}/{NUM_QUESTIONS})"
                            )
                            st.rerun()

                    except Exception as e:
                        if "duplicate key" in str(e).lower() or "23505" in str(e):
                            st.error(f"❌ {name} 학생은 이미 제출했습니다.")
                        else:
                            st.error(f"데이터 처리 중 오류가 발생했습니다: {e}")


# ---------------------------------------------------------
# TAB 2. 제출자 명단
# ---------------------------------------------------------
with tab2:
    st.subheader(f"📍 {CURRENT_WEEK} 제출 완료 명단")

    if st.button("🔄 명단 확인/새로고침"):
        try:
            today_list = get_week_submissions()

            if not today_list.empty:
                st.write(f"현재 총 {len(today_list)}명 제출 완료")
                cols = st.columns(6)

                for i, row in enumerate(today_list.itertuples(index=False)):
                    cols[i % 6].success(f"✅ {row.이름}")
            else:
                st.write("아직 제출자가 없습니다.")

        except Exception as e:
            st.error(f"데이터 로드 실패: {e}")


# ---------------------------------------------------------
# TAB 3. 교수용 성적 분석
# ---------------------------------------------------------
with tab3:
    st.header("🔐 관리자 인증")

    admin_pw = st.text_input("비밀번호를 입력하세요", type="password")

    if admin_pw == ADMIN_PASSWORD:
        try:
            response = (
                supabase.table(TABLE_NAME)
                .select("*")
                .order("주차")
                .order("학번")
                .execute()
            )

            data = pd.DataFrame(response.data)

            if not data.empty:
                st.subheader("학생별 평균 정답률")

                stats = (
                    data.groupby(["학번", "이름"])["총점"]
                    .mean()
                    .reset_index()
                )

                stats["정답률(%)"] = (
                    stats["총점"] / NUM_QUESTIONS * 100
                ).round(1)

                st.dataframe(stats, use_container_width=True)

                csv_data = data.to_csv(index=False).encode("utf-8-sig")

                st.download_button(
                    "CSV 다운로드",
                    data=csv_data,
                    file_name=f"{SUBJECT_NAME}_결과.csv",
                    mime="text/csv",
                )

            else:
                st.info("아직 제출된 데이터가 없습니다.")

        except Exception as e:
            st.error(f"데이터 로드 실패: {e}")

    elif admin_pw != "":
        st.error("비밀번호 불일치")
