"use client";
import { useState } from "react";
import { AvatarStage } from "../../avatar-engine/AvatarStage";
import { sessionApi } from "../../services/sessionApi";

export function SessionPanel({ courseId }: { courseId: string }) {
  const [question, setQuestion] = useState("");
  const [status, setStatus] = useState("Готово");
  async function ask() {
    setStatus("Отправляем вопрос…");
    await sessionApi.sendText(courseId, question);
    setStatus("Вопрос отправлен");
    setQuestion("");
  }
  return <section><AvatarStage speakerId="alexander" /><p>{status}</p><textarea value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Задайте вопрос" /><button onClick={ask}>Спросить</button></section>;
}
