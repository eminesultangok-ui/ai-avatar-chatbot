import { useEffect, useRef, useState } from 'react'
import Avatar3D from './Avatar3D'
import './App.css'

type Message = {
  sender: 'bot' | 'user'
  text: string
}

type Conversation = {
  id: number
  title: string
  messages: Message[]
}

type Language =
  | 'Turkish'
  | 'English'
  | 'Italian'
  | 'Spanish'
  | 'Hindi'

type ViewMode = 'chat' | 'video'

type LanguageOption = {
  value: Language
  label: string
  speechCode: string
}

type SpeechRecognitionInstance = {
  lang: string
  continuous: boolean
  interimResults: boolean
  start: () => void
  stop: () => void
  onstart: (() => void) | null
  onend: (() => void) | null
  onerror: (() => void) | null
  onresult: ((event: any) => void) | null
}

type SpeechRecognitionConstructor = new () =>
  SpeechRecognitionInstance

declare global {
  interface Window {
    SpeechRecognition?: SpeechRecognitionConstructor
    webkitSpeechRecognition?: SpeechRecognitionConstructor
  }
}

const languages: LanguageOption[] = [
  {
    value: 'English',
    label: 'English',
    speechCode: 'en-US',
  },
  {
    value: 'Turkish',
    label: 'Türkçe',
    speechCode: 'tr-TR',
  },
  {
    value: 'Italian',
    label: 'Italiano',
    speechCode: 'it-IT',
  },
  {
    value: 'Spanish',
    label: 'Español',
    speechCode: 'es-ES',
  },
  {
    value: 'Hindi',
    label: 'हिन्दी',
    speechCode: 'hi-IN',
  },
]

function getErrorMessage(language: Language) {
  if (language === 'Turkish') {
    return 'Üzgünüm, şu anda Ava ile bağlantı kurulamadı.'
  }

  if (language === 'Italian') {
    return 'Mi dispiace, non riesco a connettermi con Ava in questo momento.'
  }

  if (language === 'Spanish') {
    return 'Lo siento, no puedo conectar con Ava en este momento.'
  }

  if (language === 'Hindi') {
    return 'क्षमा करें, अभी Ava से कनेक्ट नहीं हो सका।'
  }

  return 'Sorry, I could not connect to Ava right now.'
}

function removeRepeatedGreeting(text: string) {
  const cleaned = text.replace(
    /^(hello there|hi there|hello|hi|hey)[!,.:\s-]*/i,
    ''
  )

  return cleaned.trim() || text
}

function createChatTitle(message: string) {
  const text = message.toLowerCase()

  if (
    text.includes('write') ||
    text.includes('email') ||
    text.includes('message') ||
    text.includes('yaz')
  ) {
    return 'Writing assistance'
  }

  if (
    text.includes('plan') ||
    text.includes('schedule') ||
    text.includes('organize') ||
    text.includes('planla')
  ) {
    return 'Planning and organisation'