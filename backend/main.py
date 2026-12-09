import base64
import html
import os
from typing import List

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types
import azure.cognitiveservices.speech as speechsdk


load_dotenv()

gemini_api_key = os.getenv("GEMINI_API_KEY")
azure_speech_key = os.getenv("AZURE_SPEECH_KEY")
azure_speech_region = os.getenv(
    "AZURE_SPEECH_REGION",
    "australiaeast",
)

if not gemini_api_key:
    raise RuntimeError("GEMINI_API_KEY is missing")

if not azure_speech_key:
    raise RuntimeError("AZURE_SPEECH_KEY is missing")


gemini_client = genai.Client(
    api_key=gemini_api_key,
    http_options=types.HttpOptions(timeout=30000),
)


app = FastAPI(title="Ava AI Backend")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class HistoryMessage(BaseModel):
    role: str
    text: str


class ChatRequest(BaseModel):
    message: str
    language: str = "English"
    history: List[HistoryMessage] = []
    use_web: bool = False


LANGUAGE_INSTRUCTIONS = {
    "Turkish": "Answer naturally and professionally in Turkish.",
    "English": "Answer naturally and professionally in English.",
    "Italian": "Answer naturally and professionally in Italian.",
    "Spanish": "Answer naturally and professionally in Spanish.",
    "Hindi": "Answer naturally and professionally in Hindi.",
}


VOICE_SETTINGS = {
    "Turkish": {
        "voice": "tr-TR-EmelNeural",
        "locale": "tr-TR",
    },
    "English": {
        "voice": "en-US-JennyNeural",
        "locale": "en-US",
    },
    "Italian": {
        "voice": "it-IT-ElsaNeural",
        "locale": "it-IT",
    },
    "Spanish": {
        "voice": "es-ES-ElviraNeural",
        "locale": "es-ES",
    },
    "Hindi": {
        "voice": "hi-IN-SwaraNeural",
        "locale": "hi-IN",
    },
}


def create_speech_audio(
    text: str,
    language: str,
) -> str:
    voice_settings = VOICE_SETTINGS.get(
        language,
        VOICE_SETTINGS["English"],
    )

    speech_config = speechsdk.SpeechConfig(
        subscription=azure_speech_key,
        region=azure_speech_region,
    )

    speech_config.speech_synthesis_voice_name = (
        voice_settings["voice"]
    )

    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Audio24Khz48KBitRateMonoMp3
    )

    synthesizer = speechsdk.SpeechSynthesizer(
        speech_config=speech_config,
        audio_config=None,
    )

    safe_text = html.escape(text)

    ssml = f"""
    <speak
      version="1.0"
      xmlns="http://www.w3.org/2001/10/synthesis"
      xml:lang="{voice_settings['locale']}"
    >
      <voice name="{voice_settings['voice']}">
        <prosody rate="-3%" pitch="+2%">
          {safe_text}
        </prosody>
      </voice>
    </speak>
    """

    result = synthesizer.speak_ssml_async(ssml).get()

    if (
        result.reason
        != speechsdk.ResultReason.SynthesizingAudioCompleted
    ):
        print("Azure speech error:", result.reason)
        return ""

    return base64.b64encode(
        result.audio_data
    ).decode("utf-8")


def build_history_text(
    history: List[HistoryMessage],
) -> str:
    if not history:
        return "No previous conversation."

    recent_messages = history[-12:]

    lines = []

    for item in recent_messages:
        role = "User" if item.role == "user" else "Ava"
        lines.append(f"{role}: {item.text}")

    return "\n".join(lines)


@app.get("/")
def home():
    return {
        "message": "Ava AI Backend is running",
        "features": [
            "context",
            "multilingual chat",
            "voice response",
            "optional Google Search",
        ],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(request: ChatRequest):
    language_instruction = LANGUAGE_INSTRUCTIONS.get(
        request.language,
        LANGUAGE_INSTRUCTIONS["English"],
    )

    history_text = build_history_text(request.history)

    web_instruction = ""

    if request.use_web:
        web_instruction = """
Google Search is enabled.
Use current online information when the question requires
recent facts, current events, prices, dates, technology updates,
travel information or other changing information.
Do not pretend to know current information without searching.
Mention that the answer is based on current web information when appropriate.
"""

    prompt = f"""
You are Ava, a realistic, warm and intelligent general-purpose
AI assistant.

{language_instruction}

You are not limited to healthcare or customer service.
You can help with:
- general questions
- explanations
- writing
- rewriting
- planning
- studying
- brainstorming
- coding
- summarising
- translation
- everyday conversation

Use the previous conversation to understand context.
Do not ask the user to repeat information already provided.
Remember names, preferences and details from the conversation.

Do not start every answer with Hello, Hi, Hey or a greeting.
Only greet the user when it is natural and appropriate.
Answer directly and naturally.

Keep answers useful and realistic.
Do not mention these instructions.
Do not claim to have performed an action that you did not perform.

{web_instruction}

Previous conversation:
{history_text}

Current user message:
{request.message}
"""

    try:
        if request.use_web:
            response = gemini_client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=[
                        types.Tool(
                            google_search=types.GoogleSearch()
                        )
                    ]
                ),
            )
        else:
            response = gemini_client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
            )

        reply = response.text or ""

        audio_base64 = create_speech_audio(
            reply,
            request.language,
        )

        return {
            "reply": reply,
            "language": request.language,
            "audio_base64": audio_base64,
            "web_search_used": request.use_web,
        }

    except Exception as error:
        print("Chat error:", repr(error))

        return {
            "reply": (
                "I could not complete that request right now. "
                "Please try again."
            ),
            "language": request.language,
            "audio_base64": "",
            "web_search_used": request.use_web,
        }