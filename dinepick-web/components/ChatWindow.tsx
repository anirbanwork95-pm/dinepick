"use client";

import { useEffect, useRef, useState } from "react";
import MessageBubble from "./MessageBubble";
import QuickReply from "./QuickReply";
import RestaurantCard from "./RestaurantCard";
import TypingIndicator from "./TypingIndicator";
import { QUESTIONS, getQuestion, nextQuestion, type QuestionKey } from "@/lib/prompts";

interface Message {
  role: "user" | "bot";
  text?: string;
  card?: any;
}

const FIRST_QUESTION = QUESTIONS["mode"];

export default function ChatWindow() {
  const [messages, setMessages] = useState<Message[]>([
    { role: "bot", text: FIRST_QUESTION.text },
  ]);
  const [currentQuestion, setCurrentQuestion] = useState<QuestionKey>("mode");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [freeInput, setFreeInput] = useState("");
  const [recommendation, setRecommendation] = useState<any>(null);
  const [links, setLinks] = useState<any>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const currentQ = getQuestion(currentQuestion, answers);

  async function handleAnswer(value: string) {
    const newAnswers = { ...answers, [currentQuestion]: value };
    setAnswers(newAnswers);

    // Add user bubble
    setMessages((prev) => [...prev, { role: "user", text: value }]);
    setFreeInput("");
    setLoading(true);

    const next = nextQuestion(currentQuestion, newAnswers);
    setCurrentQuestion(next);

    if (next === "done") {
      // Run full pipeline
      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ answers: newAnswers, currentQuestion: "done" }),
        });
        const data = await res.json();

        if (data.type === "recommendation") {
          setRecommendation(data.recommendation);
          setLinks(data.links);
          setMessages((prev) => [
            ...prev,
            { role: "bot", text: `Here's your pick! 🍽️` },
          ]);
        } else {
          setMessages((prev) => [
            ...prev,
            { role: "bot", text: data.message ?? "Something went wrong. Try again!" },
          ]);
        }
      } catch {
        setMessages((prev) => [
          ...prev,
          { role: "bot", text: "Something went wrong. Please try again!" },
        ]);
      }
    } else {
      // Show next question
      const nextQ = getQuestion(next, newAnswers);
      setMessages((prev) => [...prev, { role: "bot", text: nextQ.text }]);
    }

    setLoading(false);
  }

  function handleRetry() {
    setMessages([{ role: "bot", text: FIRST_QUESTION.text }]);
    setCurrentQuestion("mode");
    setAnswers({});
    setRecommendation(null);
    setLinks(null);
    setFreeInput("");
  }

  const isDone = currentQuestion === "done";

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {messages.map((msg, i) => (
          <MessageBubble key={i} role={msg.role} text={msg.text ?? ""} />
        ))}

        {loading && (
          <div className="flex justify-start">
            <TypingIndicator />
          </div>
        )}

        {/* Suggestion bubbles for current question */}
        {!loading && !isDone && !recommendation && currentQ?.options && (
          <div className="flex justify-start">
            <QuickReply
              options={currentQ.options}
              skipLabel={currentQ.skipLabel}
              onSelect={handleAnswer}
            />
          </div>
        )}

        {/* Recommendation card */}
        {!loading && recommendation && (
          <div className="flex justify-start mt-2">
            <RestaurantCard
              recommendation={recommendation}
              links={links}
              onRetry={handleRetry}
            />
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Text input — always visible during active conversation */}
      {!loading && !isDone && !recommendation && (
        <div className="px-4 pb-4 pt-2 border-t border-gray-100 bg-white">
          <div className="flex gap-2">
            <input
              type="text"
              value={freeInput}
              onChange={(e) => setFreeInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && freeInput.trim() && handleAnswer(freeInput.trim())}
              placeholder="Type your answer..."
              className="flex-1 px-4 py-2.5 text-sm text-gray-900 placeholder-gray-400 border border-gray-200 rounded-xl focus:outline-none focus:border-orange-400"
            />
            <button
              onClick={() => freeInput.trim() && handleAnswer(freeInput.trim())}
              disabled={!freeInput.trim()}
              className="px-4 py-2.5 bg-orange-500 text-white rounded-xl text-sm font-medium disabled:opacity-40 hover:bg-orange-600 transition-colors"
            >
              Send
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
