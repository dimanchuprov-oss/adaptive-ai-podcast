"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, Mic, Pause, Play, RotateCcw } from "lucide-react";
import { AvatarStage } from "../../avatar-engine/AvatarStage";
import { sessionApi } from "../../services/sessionApi";

export function SessionPanel({ courseId, courseTitle, onBack }: { courseId: string; courseTitle: string; onBack: () => void }) {
  const [question, setQuestion] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [answer, setAnswer] = useState("");
  const [status, setStatus] = useState("Подключение к сессии…");
  const [activeSpeaker, setActiveSpeaker] = useState("ekaterina");
  const [isSpeaking, setIsSpeaking] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const speechTimeoutRef = useRef<number | null>(null);

  const clearSpeechTimeout = useCallback(() => {
    if (speechTimeoutRef.current !== null) {
      window.clearTimeout(speechTimeoutRef.current);
      speechTimeoutRef.current = null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    sessionApi.start(courseId, (event) => {
      if (cancelled) return;
      if (event.type === "assistant.text.completed") {
        const text = String((event.payload as Record<string, unknown>)?.text ?? "");
        setAnswer(text);
        setStatus("Ответ готов");
        clearSpeechTimeout();
        setIsSpeaking(true);
        speechTimeoutRef.current = window.setTimeout(() => {
          setIsSpeaking(false);
          speechTimeoutRef.current = null;
        }, Math.min(14000, Math.max(3200, text.length * 42)));
        const speakerId = String((event.payload as Record<string, unknown>)?.speaker_id ?? "ekaterina");
        setActiveSpeaker(speakerId);
        fetch("/api/voice/synthesize", {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: new URLSearchParams({ text, voice_id: event.payload && typeof event.payload === "object" && (event.payload as Record<string, unknown>).speaker_id === "alexander" ? "filipp" : "alena" }),
        }).then((response) => response.blob()).then((blob) => {
          const url = URL.createObjectURL(blob);
          const audio = new Audio(url);
          audioRef.current?.pause();
          if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
          audioRef.current = audio;
          audioUrlRef.current = url;
          audio.onplay = () => {
            clearSpeechTimeout();
            setIsSpeaking(true);
          };
          audio.onended = () => {
            clearSpeechTimeout();
            setIsSpeaking(false);
            if (audioRef.current === audio) {
              audioRef.current = null;
              audioUrlRef.current = null;
            }
            URL.revokeObjectURL(url);
          };
          audio.onerror = () => {
            if (audioRef.current === audio) {
              audioRef.current = null;
              audioUrlRef.current = null;
            }
            URL.revokeObjectURL(url);
          };
          void audio.play().catch(() => {
            setStatus("Ответ готов · озвучивание недоступно");
            if (audioRef.current === audio) {
              audioRef.current = null;
              audioUrlRef.current = null;
            }
            URL.revokeObjectURL(url);
          });
        }).catch(() => {
          setStatus("Ответ готов · озвучивание недоступно");
        });
      } else if (event.type === "session.interrupted") {
        audioRef.current?.pause();
        audioRef.current = null;
        if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
        audioUrlRef.current = null;
        clearSpeechTimeout();
        setIsSpeaking(false);
        setStatus("Ответ прерван");
      } else if (event.type === "session.state") {
        setStatus(String((event.payload as Record<string, unknown>)?.status ?? "Готово"));
      }
    }).then((id) => {
      if (!cancelled) {
        setSessionId(id);
        setStatus("Готово");
      }
    }).catch((error: Error) => setStatus(error.message));

    return () => {
      cancelled = true;
      audioRef.current?.pause();
      audioRef.current = null;
      if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
      clearSpeechTimeout();
      sessionApi.disconnect();
    };
  }, [clearSpeechTimeout, courseId]);

  function ask() {
    if (!sessionId || !question.trim()) return;
    setStatus("Отправляем вопрос…");
    sessionApi.sendText(sessionId, question.trim());
    setQuestion("");
  }

  return (
    <main className="session-shell">
      <header className="session-topbar">
        <button className="back-button" onClick={onBack}><ArrowLeft size={16} /> Назад к курсам</button>
        <div><span>Сессия занятия</span><strong>{courseTitle}</strong></div>
        <button className="session-profile">ЛС</button>
      </header>
      <section className="session-stage">
        <div className="stage-head">
          <div><span className="live-dot" /> {status}</div>
          <div className="stage-progress"><span /><span /><span className="done" /></div>
        </div>

        <div className="presenters">
          <div className="presenter active">
            <AvatarStage speakerId="ekaterina" speaking={isSpeaking && activeSpeaker === "ekaterina"} />
            <strong>Екатерина</strong><small>Модератор</small>
          </div>
          <div className="session-dialog">
            <span className="dialog-label">Текущая тема</span>
            <h1>{courseTitle}</h1>
            {answer ? <p>{answer}</p> : <p>Разберём ключевые идеи занятия и сразу проверим понимание.</p>}
          </div>
          <div className="presenter">
            <AvatarStage speakerId="alexander" speaking={isSpeaking && activeSpeaker === "alexander"} />
            <strong>Александр</strong><small>Эксперт</small>
          </div>
        </div>

        <div className="session-controls">
          <button className="round-control" onClick={() => sessionApi.interrupt(sessionId)} disabled={!sessionId} aria-label="Перебить"><RotateCcw size={18} /></button>
          <button className="round-control" onClick={() => sessionApi.pause(sessionId)} disabled={!sessionId} aria-label="Пауза"><Pause size={18} /></button>
          <button className="ask-control" onClick={ask} disabled={!sessionId || !question.trim()}><Mic size={18} /> Спросить</button>
          <button className="round-control" onClick={() => sessionApi.resume(sessionId)} disabled={!sessionId} aria-label="Продолжить"><Play size={18} /></button>
        </div>

        <div className="question-box">
          <textarea value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Задайте вопрос по материалу занятия…" />
        </div>
      </section>
    </main>
  );
}
