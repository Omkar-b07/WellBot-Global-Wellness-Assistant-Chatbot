import { Moon, Brain, Apple, Droplets, Activity, HeartPulse } from 'lucide-react'

export const topics = [
  {
    name: 'Sleep',
    icon: Moon,
    color: 'iris',
    en: 'How can I improve my sleep?',
    hi: 'नींद की गुणवत्ता कैसे सुधारें?',
    mix: 'Meri sleep quality kaise improve karu?',
  },
  {
    name: 'Stress',
    icon: Brain,
    color: 'rose',
    en: 'What can help me manage stress?',
    hi: 'तनाव कैसे कम करें?',
    mix: 'Stress kam kaise kare?',
  },
  {
    name: 'Nutrition',
    icon: Apple,
    color: 'peach',
    en: 'How can I make my diet more balanced?',
    hi: 'संतुलित आहार कैसे लें?',
    mix: 'Healthy diet ke liye kya karna chahiye?',
  },
  {
    name: 'Hydration',
    icon: Droplets,
    color: 'blue',
    en: 'How much water should I drink?',
    hi: 'कितना पानी पीना चाहिए?',
    mix: 'Pani kitna peena chahiye?',
  },
  {
    name: 'Exercise',
    icon: Activity,
    color: 'green',
    en: 'How do I start an exercise routine?',
    hi: 'व्यायाम कैसे शुरू करूँ?',
    mix: 'Roz exercise kaise shuru karu?',
  },
  {
    name: 'Prevention',
    icon: HeartPulse,
    color: 'sand',
    en: 'How can I prevent a cold?',
    hi: 'सर्दी से बचाव कैसे करें?',
    mix: 'Sardi se kaise bachu?',
  },
]
export function sample(topic, lang) {
  return lang === 'hi'
    ? `यह “${topic.hi}” का नमूना है। यहाँ समीक्षा के बाद जानकारी और उसका स्रोत दिखाई देंगे।`
    : `You picked ${topic.name.toLowerCase()}. In a live chat, WellBot would look for an approved answer on this topic. If available, the reply and its source would appear here.`
}
