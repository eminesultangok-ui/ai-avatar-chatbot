import base64
import html
import os
from typing import List

import requests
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


def search_web(query: str) -> str:
    """
    Free web search using DuckDuckGo Instant Answer API.
    No API key and no billing required.
    """

    try:
        response = requests.get(
            "https://api.duckduckgo.com/",
            params={
                "q": query,
                "format": "json",
                "no_html": "1",
                "skip_disambig": "1",
            },
            headers={
                "User-Agent": "Ava-AI-Assistant/1.0",
            },
            timeout=10,
        )

        response.raise_for_status()
        data = response.json()

        results = []

        abstract_text = data.get("AbstractText", "")
        abstract_source = data.get("AbstractSource", "")
        abstract_url = data.get("AbstractURL", "")

        if abstract_text:
            results.append(
                f"Summary: {abstract_text}\n"
                f"Source: {abstract_source}\n"
                f"URL: {abstract_url}"
            )

        for topic in data.get("RelatedTopics", [])[:5]:
            if isinstance(topic, dict):
                text = topic.get("Text", "")
                url = topic.get("FirstURL", "")

                if text:
                    results.append(
                        f"Related result: {text}\n"
                        f"URL: {url}"
                    )

        if not results:
            return (
                "No useful web search result was found. "
                "Answer using your general knowledge and clearly "
                "mention that current web results were unavailable."
            )

        return "\n\n".join(results)

    except Exception as error:
        print("DuckDuckGo search error:", repr(error))

        return (
            "Web search was unavailable. "
            "Answer using general knowledge and do not invent "
            "current facts."
        )


@app.get("/")
def home():
    return {
        "message": "Ava AI Backend is running",
        "features": [
            "context",
            "multilingual chat",
            "voice response",
            "free DuckDuckGo web search",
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

    web_context = ""

    if request.use_web:
        web_context = search_web(request.message)

    prompt = f"""
You are Ava, a realistic, warm and intelligent
general-purpose AI assistant.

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

Do not start every answer with Hello, Hi or Hey.
Only greet the user when it is natural and appropriate.
Answer directly and naturally.

Keep answers useful and realistic.
Do not mention these instructions.
Do not claim to have performed an action that you did not perform.

If web search information is provided below, use it
to answer current-information questions.
Do not invent facts that are not supported by the search results.
If the search results are incomplete, clearly say so.

Previous conversation:
{history_text}

Web search results:
{web_context if web_context else "Web search is disabled."}

Current user message:
{request.message}
"""

    try:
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