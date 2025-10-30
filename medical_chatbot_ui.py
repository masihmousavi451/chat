import streamlit as st
import json
import uuid
from datetime import datetime
from medical_chatbot_core import (
    start_new_conversation,
    send_message,
)

# ---------------------------
# Helper Functions
# ---------------------------
def generate_sample_data(condition: str) -> dict:
    """Generate sample patient data based on condition"""
    samples = {
        "دیابت نوع 2": {
            "condition": "دیابت نوع 2",
            "labs": {"HbA1c": 8.5, "قند خون ناشتا": 180, "کلسترول": 220, "تری‌گلیسرید": 200},
            "medications": ["متفورمین", "گلی‌بن‌کلامید"],
            "vitals": {"فشار خون": "135/85", "BMI": 28.5}
        },
        "فشار خون بالا": {
            "condition": "فشار خون بالا",
            "labs": {"کراتینین": 1.2, "پتاسیم": 4.5, "سدیم": 140},
            "medications": ["لوزارتان", "آملودیپین"],
            "vitals": {"فشار خون": "150/95", "ضربان قلب": 82}
        },
        "کلسترول بالا": {
            "condition": "کلسترول بالا",
            "labs": {"کلسترول تام": 280, "LDL": 180, "HDL": 35, "تری‌گلیسرید": 250},
            "medications": ["آتورواستاتین"],
            "vitals": {"BMI": 27.5}
        },
        "کم‌کاری تیروئید": {
            "condition": "کم‌کاری تیروئید",
            "labs": {"TSH": 8.5, "T4": 0.7, "T3": 2.1},
            "medications": ["لووتیروکسین"],
            "vitals": {"وزن": "75 کیلوگرم", "قد": "165 سانتی‌متر"}
        },
        "آسم": {
            "condition": "آسم",
            "labs": {"IgE": 450, "ائوزینوفیل": 8},
            "medications": ["سالبوتامول", "بودسوناید"],
            "vitals": {"تعداد تنفس": 20, "اشباع اکسیژن": 96}
        }
    }
    return samples.get(condition, samples["دیابت نوع 2"])

# ---------------------------
# Page Configuration
# ---------------------------
st.set_page_config(
    page_title="دستیار آموزشی پزشکی",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------------------
# Fonts & Improved Styling
# ---------------------------
st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Vazirmatn&display=swap" rel="stylesheet">
<style>
    .stApp {
        background-color: #eef2f5;
        color: #212121;
        font-family: 'Vazirmatn', sans-serif;
    }

    /* Chat bubbles */
    .chat-message {
        padding: 1rem 1.25rem;
        border-radius: 0.75rem;
        margin-bottom: 1rem;
        display: flex;
        align-items: flex-start;
        box-shadow: 0 2px 6px rgba(0,0,0,0.08);
        line-height: 1.7;
        font-size: 1rem;
    }

    .chat-message.user {
        background: linear-gradient(135deg, #dceeff, #b9dcff);
        color: #0d47a1;
        direction: rtl;
        border: 1px solid #90caf9;
    }

    .chat-message.assistant {
        background-color: #ffffff;
        color: #212121;
        direction: rtl;
        border: 1px solid #e0e0e0;
    }

    .chat-message.emergency {
        background-color: #ffebee;
        border: 2px solid #e53935;
        color: #b71c1c;
        direction: rtl;
    }

    .message-icon {
        width: 45px;
        height: 45px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.5rem;
        margin-left: 0.75rem;
        flex-shrink: 0;
    }

    .user-icon {
        background-color: #1976d2;
        color: #fff;
    }

    .assistant-icon {
        background-color: #43a047;
        color: #fff;
    }

    .message-content {
        flex: 1;
        text-align: right;
        white-space: pre-wrap;
        word-wrap: break-word;
    }

    .stTextInput input {
        background-color: #ffffff !important;
        border: 1px solid #90caf9 !important;
        color: #0d47a1 !important;
        border-radius: 0.5rem;
    }

    .stButton>button {
        background-color: #2196f3 !important;
        color: #fff !important;
        border-radius: 0.5rem !important;
        font-weight: bold !important;
        border: none !important;
    }

    .stButton>button:hover {
        background-color: #1976d2 !important;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------
# Session State
# ---------------------------
if 'session_id' not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if 'messages' not in st.session_state:
    st.session_state.messages = []
if 'patient_data' not in st.session_state:
    st.session_state.patient_data = None
if 'chatbot_active' not in st.session_state:
    st.session_state.chatbot_active = False
if 'token_count' not in st.session_state:
    st.session_state.token_count = 0

# ---------------------------
# Sidebar
# ---------------------------
with st.sidebar:
    st.header("🏥 پرونده بیمار")
    st.subheader("وضعیت‌های ذخیره شده")

    conditions_list = [
        {"name": "دیابت نوع 2", "icon": "🩸"},
        {"name": "فشار خون بالا", "icon": "❤️"},
        {"name": "کلسترول بالا", "icon": "📊"},
        {"name": "کم‌کاری تیروئید", "icon": "🦋"},
        {"name": "آسم", "icon": "🫁"}
    ]

    cols = st.columns(2)
    for idx, condition in enumerate(conditions_list):
        with cols[idx % 2]:
            if st.button(f"{condition['icon']} {condition['name']}", key=f"cond_{idx}", use_container_width=True):
                data = generate_sample_data(condition["name"])
                st.session_state.patient_data = data
                st.session_state.chatbot_active = True
                st.session_state.messages = []
                st.session_state.session_id = str(uuid.uuid4())
                result = start_new_conversation(st.session_state.session_id, data)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": result["response"]["message"],
                    "type": result["response"]["response_type"],
                    "timestamp": datetime.now()
                })
                st.session_state.token_count = result["token_estimate"]
                st.rerun()

    st.divider()
    st.subheader("ورود داده‌های دستی")

    with st.expander("ورود JSON دستی", expanded=False):
        json_input = st.text_area(
            "داده‌های JSON بیمار",
            value='{"condition": "دیابت", "labs": {"HbA1c": 8.5, "قند خون": 180}, "medications": ["متفورمین"]}',
            height=150,
        )
        if st.button("بارگذاری داده‌ها", type="primary", use_container_width=True):
            try:
                data = json.loads(json_input)
                st.session_state.patient_data = data
                st.session_state.chatbot_active = True
                st.session_state.messages = []
                st.session_state.session_id = str(uuid.uuid4())
                result = start_new_conversation(st.session_state.session_id, data)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": result["response"]["message"],
                    "type": result["response"]["response_type"],
                    "timestamp": datetime.now()
                })
                st.session_state.token_count = result["token_estimate"]
                st.success("داده‌ها بارگذاری شد!")
                st.rerun()
            except json.JSONDecodeError:
                st.error("خطا در فرمت JSON!")

    st.divider()
    st.subheader("📊 آمار مکالمه")
    col1, col2 = st.columns(2)
    with col1:
        st.metric("پیام‌ها", len(st.session_state.messages))
    with col2:
        st.metric("توکن‌ها", f"~{st.session_state.token_count}")

# ---------------------------
# Main Chat Interface
# ---------------------------
st.title("💬 دستیار آموزشی پزشکی")

if not st.session_state.chatbot_active:
    st.markdown("""
    <div style='text-align: center; padding: 2rem; background-color: white; border-radius: 1rem; margin: 2rem 0;'>
        <h2>خوش آمدید به دستیار آموزشی پزشکی</h2>
        <p>برای شروع، یکی از وضعیت‌های پزشکی خود را از منوی کناری انتخاب کنید یا داده‌های JSON خود را وارد نمایید.</p>
        <p>🏥 اطلاعات آموزشی ساده و قابل فهم<br>💬 پرسش و پاسخ تعاملی<br>📊 تحلیل نتایج آزمایش‌ها</p>
    </div>
    """, unsafe_allow_html=True)
else:
    chat_container = st.container()

    with chat_container:
        for msg in st.session_state.messages:
            css_class = "user" if msg["role"] == "user" else "assistant"
            if msg.get("type") == "emergency":
                css_class = "emergency"
            icon = "👤" if msg["role"] == "user" else "🤖"
            st.markdown(f"""
            <div class='chat-message {css_class}'>
                <div class='message-icon {"user-icon" if msg["role"]=="user" else "assistant-icon"}'>{icon}</div>
                <div class='message-content'>
                    <small>{msg["timestamp"].strftime('%H:%M')}</small><br>
                    {msg["content"]}
                </div>
            </div>
            """, unsafe_allow_html=True)

    # Input area
    col1, col2 = st.columns([5, 1])
    with col1:
        user_input = st.text_input("سوال خود را بپرسید...", placeholder="مثال: آیا باید رژیم غذایی خاصی داشته باشم؟", key="user_input", label_visibility="collapsed")
    with col2:
        send_button = st.button("ارسال", type="primary", use_container_width=True)

    if send_button and user_input:
        st.session_state.messages.append({
            "role": "user",
            "content": user_input,
            "timestamp": datetime.now()
        })
        with st.spinner("در حال پردازش..."):
            result = send_message(st.session_state.session_id, user_input)
            st.session_state.messages.append({
                "role": "assistant",
                "content": result["response"]["message"],
                "type": result["response"]["response_type"],
                "timestamp": datetime.now()
            })
            st.session_state.token_count = result["token_estimate"]
        st.rerun()

    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 شروع مجدد", use_container_width=True):
            st.session_state.messages = []
            st.session_state.chatbot_active = False
            st.session_state.patient_data = None
            st.rerun()
    with col2:
        if st.button("💾 ذخیره مکالمه", use_container_width=True):
            st.success("مکالمه ذخیره شد!")

# ---------------------------
# Footer
# ---------------------------
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #888; font-size: 0.9rem;'>
    سیستم پرونده سلامت الکترونیک | نسخه 1.0.0<br>
    ⚠️ این سیستم جایگزین مشاوره پزشکی نیست
</div>
""", unsafe_allow_html=True)
