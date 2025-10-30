from langchain_openai import ChatOpenAI
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain.prompts import ChatPromptTemplate
from typing import Dict, List, Optional, Any
import os
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
from dotenv import load_dotenv


# Load .env file automatically
load_dotenv()

# ---------------------------
# Configuration
# ---------------------------

# Data Models
# ---------------------------
@dataclass
class PatientData:
    """Flexible patient data structure"""
    condition: str
    labs: Dict[str, Any] = None
    medications: List[str] = None
    vitals: Dict[str, Any] = None
    allergies: List[str] = None
    history: List[str] = None
    demographics: Dict[str, Any] = None
    last_visit: str = None

    def to_context_string(self) -> str:
        """Convert patient data to readable context"""
        context_parts = [f"وضعیت بیمار: {self.condition}"]

        if self.labs:
            context_parts.append("آزمایشات:")
            for key, value in self.labs.items():
                context_parts.append(f"  - {key}: {value}")

        if self.medications:
            context_parts.append(f"داروها: {', '.join(self.medications)}")

        if self.vitals:
            context_parts.append("علائم حیاتی:")
            for key, value in self.vitals.items():
                context_parts.append(f"  - {key}: {value}")

        if self.allergies:
            context_parts.append(f"آلرژی‌ها: {', '.join(self.allergies)}")

        return "\n".join(context_parts)


class ResponseType(Enum):
    EDUCATIONAL = "educational"
    EMERGENCY = "emergency"
    REFERRAL = "referral"
    GENERAL = "general"


@dataclass
class ChatResponse:
    """Structured chat response"""
    message: str
    response_type: ResponseType
    escalate: bool = False
    refer_to_clinician: bool = False
    confidence: float = 1.0
    timestamp: str = None

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()

# ---------------------------
# Prompt System
# ---------------------------
SYSTEM_PROMPT = """شما دستیار آموزشی پزشکی هستید.

قوانین:
1. بدون تجویز دارو - فقط آموزش
2. براساس داده‌های واقعی بیمار
3. علائم اورژانسی → ارجاع فوری
4. لحن ساده و دوستانه
5. پاسخ مختصر و مفید

محدودیت‌ها:
- تجویز دارو ممنوع
- فقط آموزش و راهنمایی
- ارجاع در موارد لازم
"""

INITIAL_EDUCATION_PROMPT = """براساس اطلاعات بیمار:
{patient_context}

توضیح آموزشی کوتاه شامل:
1. تفسیر نتایج (2-3 جمله)
2. معنی برای بیمار (2-3 جمله)
3. توصیه‌های عملی (3-5 مورد)

پاسخ حداکثر 200 کلمه.
"""

# ---------------------------
# Medical Chatbot Class
# ---------------------------
class MedicalChatbot:
    """Professional medical chatbot with memory and context management"""

    def __init__(
        self,
        session_id: str,  # FIXED: Now accepts and stores session_id
        model: str = "gpt-4o-mini",
        temperature: float = 0.3,
        max_tokens: int = 500,
        memory_window: int = 10
    ):
        self.session_id = session_id  # FIXED: Store session_id
        self.llm = ChatOpenAI(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens
        )

        self.histories: Dict[str, InMemoryChatMessageHistory] = {}
        self.patient_data: Optional[PatientData] = None
        self.memory_window = memory_window
        self._init_chain()

    def _get_history(self, session_id: str):
        """Retrieve or create chat history for each session"""
        if session_id not in self.histories:
            self.histories[session_id] = InMemoryChatMessageHistory()
        # Optional: implement window trimming manually
        history = self.histories[session_id]
        if len(history.messages) > self.memory_window:
            history.messages = history.messages[-self.memory_window:]
        return history

    def _init_chain(self):
        """Initialize conversation pipeline"""
        self.prompt = ChatPromptTemplate.from_template(
            """{system_prompt}

Conversation so far:
{history}

User: {input}
Assistant:"""
        )

        base_chain = self.prompt.partial(system_prompt=SYSTEM_PROMPT) | self.llm

        self.conversation_chain = RunnableWithMessageHistory(
            base_chain,
            self._get_history,
            input_messages_key="input",
            history_messages_key="history",
        )

    def set_patient_context(self, patient_data: Dict[str, Any]):
        """Set patient context from provided data"""
        self.patient_data = PatientData(
            condition=patient_data.get("condition", "نامشخص"),
            labs=patient_data.get("labs"),
            medications=patient_data.get("medications"),
            vitals=patient_data.get("vitals"),
            allergies=patient_data.get("allergies"),
            history=patient_data.get("history"),
            demographics=patient_data.get("demographics"),
            last_visit=patient_data.get("last_visit")
        )

        context_message = f"اطلاعات بیمار:\n{self.patient_data.to_context_string()}"
        # FIXED: Use self.session_id instead of hardcoded "initial_session"
        history = self._get_history(self.session_id)
        history.add_ai_message(context_message)

    def generate_initial_education(self) -> ChatResponse:
        """Generate initial educational content"""
        if not self.patient_data:
            return ChatResponse(
                message="اطلاعات بیمار موجود نیست.",
                response_type=ResponseType.GENERAL
            )

        prompt = INITIAL_EDUCATION_PROMPT.format(
            patient_context=self.patient_data.to_context_string()
        )

        # FIXED: Use self.session_id instead of hardcoded "initial_session"
        response = self.conversation_chain.invoke(
            {"input": prompt},
            config={"configurable": {"session_id": self.session_id}}
        )

        response_text = getattr(response, "content", str(response))
        escalate = self._check_emergency_keywords(response_text)
        refer = self._check_referral_keywords(response_text)

        return ChatResponse(
            message=response_text,
            response_type=ResponseType.EDUCATIONAL,
            escalate=escalate,
            refer_to_clinician=refer
        )

    def continue_conversation(self, user_message: str) -> ChatResponse:
        """Continue conversation"""
        if not self.patient_data:
            return ChatResponse(
                message="لطفاً ابتدا یک وضعیت پزشکی انتخاب کنید.",
                response_type=ResponseType.GENERAL
            )

        if "دارو" in user_message or "تجویز" in user_message:
            user_message += "\n(یادآوری: من نمی‌توانم دارو تجویز کنم)"

        # FIXED: Use self.session_id instead of hardcoded "chat_session"
        response = self.conversation_chain.invoke(
            {"input": user_message},
            config={"configurable": {"session_id": self.session_id}}
        )

        response_text = getattr(response, "content", str(response))
        escalate = self._check_emergency_keywords(response_text)
        refer = self._check_referral_keywords(response_text)
        response_type = (
            ResponseType.EMERGENCY if escalate else
            ResponseType.REFERRAL if refer else
            ResponseType.GENERAL
        )

        return ChatResponse(
            message=response_text,
            response_type=response_type,
            escalate=escalate,
            refer_to_clinician=refer
        )

    def _check_emergency_keywords(self, text: str) -> bool:
        emergency_keywords = ["اورژانس", "فوری", "بحرانی", "خطرناک", "115", "درد قفسه سینه", "تنگی نفس شدید"]
        return any(k in text for k in emergency_keywords)

    def _check_referral_keywords(self, text: str) -> bool:
        referral_keywords = ["مراجعه به پزشک", "ویزیت پزشک", "متخصص", "پیگیری", "معاینه", "بررسی بیشتر"]
        return any(k in text for k in referral_keywords)

    def reset_conversation(self):
        """FIXED: Clear only this session's history"""
        if self.session_id in self.histories:
            del self.histories[self.session_id]
        self.patient_data = None

    def get_conversation_history(self) -> List[Dict]:
        """FIXED: Get history for this session only"""
        history = self._get_history(self.session_id)
        return [
            {"type": msg.__class__.__name__, "content": msg.content}
            for msg in history.messages
        ]

    def get_token_usage_estimate(self) -> int:
        """FIXED: Calculate tokens for this session only"""
        total_chars = sum(len(m.content) for m in self._get_history(self.session_id).messages)
        return total_chars // 4


# ---------------------------
# Chatbot Manager
# ---------------------------
class ChatbotManager:
    _instances: Dict[str, MedicalChatbot] = {}

    @classmethod
    def get_or_create_chatbot(cls, session_id: str) -> MedicalChatbot:
        if session_id not in cls._instances:
            # FIXED: Pass session_id to constructor
            cls._instances[session_id] = MedicalChatbot(session_id=session_id)
        return cls._instances[session_id]


# ---------------------------
# API Functions
# ---------------------------
def start_new_conversation(session_id: str, patient_data: Dict) -> Dict:
    chatbot = ChatbotManager.get_or_create_chatbot(session_id)
    chatbot.reset_conversation()
    chatbot.set_patient_context(patient_data)
    response = chatbot.generate_initial_education()
    return {
        "session_id": session_id,
        "response": asdict(response),
        "token_estimate": chatbot.get_token_usage_estimate()
    }


def send_message(session_id: str, message: str) -> Dict:
    chatbot = ChatbotManager.get_or_create_chatbot(session_id)
    response = chatbot.continue_conversation(message)
    return {
        "session_id": session_id,
        "response": asdict(response),
        "token_estimate": chatbot.get_token_usage_estimate()
    }


def get_conversation_history(session_id: str) -> Dict:
    chatbot = ChatbotManager.get_or_create_chatbot(session_id)
    return {
        "session_id": session_id,
        "history": chatbot.get_conversation_history(),
        "token_estimate": chatbot.get_token_usage_estimate()
    }


# ---------------------------
# Example Usage
# ---------------------------
if __name__ == "__main__":
    sample_patient = {
        "condition": "دیابت نوع 2",
        "labs": {"HbA1c": 8.5, "قند خون ناشتا": 180, "کلسترول": 220, "HDL": 35, "LDL": 150},
        "medications": ["متفورمین", "گلی‌بن‌کلامید"],
        "vitals": {"فشار خون": "140/90", "BMI": 29.5, "ضربان قلب": 78},
        "allergies": ["پنی‌سیلین"],
        "demographics": {"age": 55, "gender": "مرد"},
    }

    result = start_new_conversation("test_session_123", sample_patient)
    print("Initial Education:")
    print(result["response"]["message"])
    print(f"\nToken usage: ~{result['token_estimate']}")

    result = send_message("test_session_123", "آیا باید رژیم غذایی خاصی داشته باشم؟")
    print("\nFollow-up Response:")
    print(result["response"]["message"])