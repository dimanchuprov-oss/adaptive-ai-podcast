"use client";

import { KeyboardEvent, useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, BookOpen, CheckCircle2, Mic, Pause, Play, RotateCcw, Send, Square } from "lucide-react";
import { RecorderHandle, startMicRecording } from "../../audio-engine/micRecorder";
import { AvatarStage } from "../../avatar-engine/AvatarStage";
import { sessionApi } from "../../services/sessionApi";

type Citation = {
  source_id: string;
  locator: string;
  filename?: string;
  excerpt?: string;
};

type PlanBlock = {
  id: string;
  title: string;
  status: string;
  reason?: string;
};

type QuizQuestion = {
  id: string;
  block_id: string;
  text: string;
  options: string[];
};

const STATE_LABELS: Record<string, string> = {
  connected: "Готово · можно задавать вопросы",
  listening: "Слушаю… нажмите «Стоп», чтобы отправить",
  thinking: "Ведущий подбирает ответ по материалам…",
  active: "Занятие продолжается",
  paused: "Пауза",
  interrupted: "Ответ прерван",
};

function computeSubtitleIndex(segments: string[], progress: number): number {
  const weights = segments.map((segment) => Math.max(1, segment.length));
  const total = weights.reduce((sum, weight) => sum + weight, 0);
  let consumed = 0;
  const index = weights.findIndex((weight) => {
    consumed += weight / total;
    return progress < consumed;
  });
  return index < 0 ? segments.length - 1 : index;
}

export function SessionPanel({
  courseId,
  courseTitle,
  onBack,
}: {
  courseId: string;
  courseTitle: string;
  onBack: () => void;
}) {
  const [question, setQuestion] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [answer, setAnswer] = useState("");
  const [lastVoiceQuery, setLastVoiceQuery] = useState<string | null>(null);
  const [subtitleSegments, setSubtitleSegments] = useState<string[]>([]);
  const [subtitleIndex, setSubtitleIndex] = useState(0);
  const [citations, setCitations] = useState<Citation[]>([]);
  const [expandedCitation, setExpandedCitation] = useState<number | null>(null);
  const [planBlocks, setPlanBlocks] = useState<PlanBlock[]>([]);
  const [progressPercent, setProgressPercent] = useState(0);
  const [quiz, setQuiz] = useState<QuizQuestion | null>(null);
  const [isQuizBusy, setIsQuizBusy] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [status, setStatus] = useState("Подключение к сессии…");
  const [sessionState, setSessionState] = useState("connected");
  const [activeSpeaker, setActiveSpeaker] = useState("alexander");
  const [emotion, setEmotion] = useState("neutral");
  const [isSpeaking, setIsSpeaking] = useState(false);

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const webAudioCtxRef = useRef<AudioContext | null>(null);
  const webAudioSourceRef = useRef<AudioBufferSourceNode | null>(null);
  const subtitleTimerRef = useRef<number | null>(null);
  const speechTimeoutRef = useRef<number | null>(null);
  const recorderRef = useRef<RecorderHandle | null>(null);
  const isRecordingRef = useRef(false);
  const voiceRequestIdRef = useRef(0);
  const utteranceCounterRef = useRef(0);
  const browserSpeechRef = useRef<SpeechSynthesisUtterance | null>(null);
  const mountedRef = useRef(true);

  const clearSpeechTimeout = useCallback(() => {
    if (speechTimeoutRef.current !== null) {
      window.clearTimeout(speechTimeoutRef.current);
      speechTimeoutRef.current = null;
    }
  }, []);

  const stopPlayback = useCallback(() => {
    utteranceCounterRef.current += 1;
    window.speechSynthesis?.cancel();
    browserSpeechRef.current = null;
    clearSpeechTimeout();
    if (subtitleTimerRef.current !== null) {
      window.clearInterval(subtitleTimerRef.current);
      subtitleTimerRef.current = null;
    }
    if (webAudioSourceRef.current) {
      webAudioSourceRef.current.onended = null;
      try {
        webAudioSourceRef.current.stop();
      } catch {
        // Source already stopped.
      }
      webAudioSourceRef.current.disconnect();
      webAudioSourceRef.current = null;
    }
    if (webAudioCtxRef.current) {
      void webAudioCtxRef.current.close().catch(() => undefined);
      webAudioCtxRef.current = null;
    }
    if (audioRef.current) {
      audioRef.current.onplay = null;
      audioRef.current.ontimeupdate = null;
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    setIsSpeaking(false);
  }, [clearSpeechTimeout]);

  const speakUtterance = useCallback((
    text: string,
    speakerId: string,
    nextEmotion: string,
    isFallback = false,
  ) => {
    stopPlayback();
    const utteranceId = utteranceCounterRef.current;

    // Keep each subtitle readable: first split at sentence boundaries, then
    // break long sentences into short word groups for the speech rhythm.
    const sentences = text.match(/[^.!?…]+[.!?…]+|[^.!?…]+$/g)?.map((segment) => segment.trim()).filter(Boolean) ?? [text];
    const segments = sentences.flatMap((sentence) => {
      if (sentence.length <= 88) return [sentence];
      const words = sentence.split(/\s+/);
      const chunks: string[] = [];
      let chunk = "";
      for (const word of words) {
        const candidate = chunk ? `${chunk} ${word}` : word;
        if (chunk && candidate.length > 78) {
          chunks.push(chunk);
          chunk = word;
        } else {
          chunk = candidate;
        }
      }
      if (chunk) chunks.push(chunk);
      return chunks;
    }).filter(Boolean);
    setAnswer(text);
    setSubtitleSegments(segments);
    setSubtitleIndex(0);
    setActiveSpeaker(speakerId);
    setEmotion(nextEmotion);
    setSessionState("active");
    setStatus(isFallback ? "Ответ готов (резервный режим)" : "Ответ готов");

    const voiceId = speakerId === "alexander" ? "filipp" : "alena";
    const speakInBrowser = () => {
      if (!mountedRef.current || utteranceCounterRef.current !== utteranceId || !window.speechSynthesis) return;
      clearSpeechTimeout();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = "ru-RU";
      utterance.rate = 0.96;
      utterance.pitch = speakerId === "alexander" ? 0.92 : 1.04;
      const segmentStarts: number[] = [];
      let segmentCursor = 0;
      for (const segment of segments) {
        segmentStarts.push(segmentCursor);
        segmentCursor += segment.length + 1;
      }
      const voices = window.speechSynthesis.getVoices();
      const russianVoice = voices.find((voice) => voice.lang.toLowerCase().startsWith("ru"));
      if (russianVoice) utterance.voice = russianVoice;
      browserSpeechRef.current = utterance;
      utterance.onboundary = (event) => {
        if (utteranceCounterRef.current !== utteranceId || typeof event.charIndex !== "number") return;
        let index = 0;
        for (let cursor = 0; cursor < segmentStarts.length; cursor += 1) {
          if (segmentStarts[cursor] <= event.charIndex) index = cursor;
          else break;
        }
        setSubtitleIndex(index);
      };
      utterance.onend = () => {
        if (browserSpeechRef.current === utterance) browserSpeechRef.current = null;
        if (utteranceCounterRef.current === utteranceId) setIsSpeaking(false);
      };
      utterance.onerror = () => {
        if (browserSpeechRef.current === utterance) browserSpeechRef.current = null;
        if (utteranceCounterRef.current === utteranceId) {
          setIsSpeaking(false);
          setStatus("Ответ готов · озвучивание недоступно");
        }
      };
      setIsSpeaking(true);
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utterance);
    };
    setIsSpeaking(true);
    fetch("/api/voice/synthesize", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ text, voice_id: voiceId }),
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("TTS unavailable");
        return response.blob();
      })
      .then((blob) => {
        if (!mountedRef.current || utteranceCounterRef.current !== utteranceId) {
          return;
        }
        if (blob.size === 0) {
          speakInBrowser();
          return;
        }

        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audioRef.current = audio;
        audioUrlRef.current = url;

        const cleanupAudio = () => {
          if (audioRef.current === audio) audioRef.current = null;
          if (audioUrlRef.current === url) audioUrlRef.current = null;
          URL.revokeObjectURL(url);
        };

        let fallbackStarted = false;
        const playViaWebAudio = async () => {
          const AudioCtx =
            window.AudioContext ||
            (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
          if (!AudioCtx) {
            speakInBrowser();
            return;
          }
          const ctx = new AudioCtx();
          webAudioCtxRef.current = ctx;
          try {
            const buffer = await ctx.decodeAudioData(await blob.arrayBuffer());
            if (!mountedRef.current || utteranceCounterRef.current !== utteranceId) {
              void ctx.close().catch(() => undefined);
              if (webAudioCtxRef.current === ctx) webAudioCtxRef.current = null;
              return;
            }
            if (ctx.state === "suspended") {
              await Promise.race([
                ctx.resume(),
                new Promise<void>((resolve) => window.setTimeout(resolve, 150)),
              ]);
            }
            if (!mountedRef.current || utteranceCounterRef.current !== utteranceId) {
              void ctx.close().catch(() => undefined);
              if (webAudioCtxRef.current === ctx) webAudioCtxRef.current = null;
              return;
            }
            if (ctx.state !== "running") {
              void ctx.close().catch(() => undefined);
              if (webAudioCtxRef.current === ctx) webAudioCtxRef.current = null;
              setIsSpeaking(false);
              setStatus("Ответ готов · озвучивание заблокировано браузером");
              return;
            }
            const source = ctx.createBufferSource();
            source.buffer = buffer;
            source.connect(ctx.destination);
            webAudioSourceRef.current = source;

            const startedAt = ctx.currentTime;
            const duration = Math.max(buffer.duration, 0.1);
            subtitleTimerRef.current = window.setInterval(() => {
              if (utteranceCounterRef.current !== utteranceId || ctx.state !== "running") return;
              const progress = Math.min(1, Math.max(0, (ctx.currentTime - startedAt) / duration));
              setSubtitleIndex(computeSubtitleIndex(segments, progress));
            }, 120);

            source.onended = () => {
              if (subtitleTimerRef.current !== null) {
                window.clearInterval(subtitleTimerRef.current);
                subtitleTimerRef.current = null;
              }
              if (webAudioSourceRef.current === source) webAudioSourceRef.current = null;
              if (webAudioCtxRef.current === ctx) webAudioCtxRef.current = null;
              void ctx.close().catch(() => undefined);
              if (utteranceCounterRef.current === utteranceId) setIsSpeaking(false);
            };
            setIsSpeaking(true);
            source.start(0);
          } catch (webAudioError) {
            console.warn("Web Audio TTS fallback failed", webAudioError);
            if (webAudioCtxRef.current === ctx) webAudioCtxRef.current = null;
            void ctx.close().catch(() => undefined);
            if (mountedRef.current && utteranceCounterRef.current === utteranceId) {
              speakInBrowser();
            }
          }
        };

        const handlePlaybackFailure = (reason: string, err?: unknown) => {
          if (fallbackStarted || utteranceCounterRef.current !== utteranceId) return;
          fallbackStarted = true;
          clearSpeechTimeout();
          console.warn("HTMLAudioElement playback failed", {
            reason,
            code: audio.error?.code,
            message: audio.error?.message,
            type: blob.type,
            size: blob.size,
            err,
          });
          cleanupAudio();
          void playViaWebAudio();
        };

        audio.onplay = () => {
          if (utteranceCounterRef.current !== utteranceId) {
            audio.pause();
            cleanupAudio();
            return;
          }
          clearSpeechTimeout();
          setIsSpeaking(true);
        };
        audio.ontimeupdate = () => {
          if (!Number.isFinite(audio.duration) || audio.duration <= 0) return;
          setSubtitleIndex(computeSubtitleIndex(segments, audio.currentTime / audio.duration));
        };
        audio.onended = () => {
          clearSpeechTimeout();
          if (utteranceCounterRef.current === utteranceId) setIsSpeaking(false);
          cleanupAudio();
        };
        audio.onerror = () => {
          handlePlaybackFailure("onerror");
        };

        void audio.play().catch((err: unknown) => {
          if (fallbackStarted || utteranceCounterRef.current !== utteranceId) return;
          if (err instanceof DOMException && err.name === "NotAllowedError") {
            fallbackStarted = true;
            clearSpeechTimeout();
            setIsSpeaking(false);
            setStatus("Ответ готов · озвучивание заблокировано браузером");
            cleanupAudio();
            return;
          }
          handlePlaybackFailure("play_rejected", err);
        });
      })
      .catch(() => {
        if (!mountedRef.current || utteranceCounterRef.current !== utteranceId) return;
        speakInBrowser();
        if (isFallback) setStatus("Ответ готов (резервный режим)");
      });
  }, [clearSpeechTimeout, stopPlayback]);

  useEffect(() => {
    mountedRef.current = true;
    let cancelled = false;

    sessionApi.start(courseId, (event) => {
      if (cancelled) return;
      const payload = (event.payload ?? {}) as Record<string, unknown>;

      if (event.type === "assistant.text.completed") {
        const text = String(payload.text ?? "");
        const speakerId = String(payload.speaker_id ?? "alexander");
        const nextEmotion = String(payload.emotion ?? "speaking");
        const isFallback = Boolean(payload.fallback);
        const rawCitations = Array.isArray(payload.citations) ? (payload.citations as Citation[]) : [];

        setCitations(rawCitations);
        setExpandedCitation(null);
        setQuiz(null);
        speakUtterance(text, speakerId, nextEmotion, isFallback);
      } else if (event.type === "session.interrupted") {
        if (isRecordingRef.current) {
          return;
        }
        stopPlayback();
        setSessionState("interrupted");
        setStatus("Ответ прерван");
      } else if (event.type === "session.error") {
        stopPlayback();
        setSessionState("error");
        setStatus(String(payload.detail ?? "Ошибка соединения с сессией"));
      } else if (event.type === "session.state") {
        const nextState = String(payload.status ?? "active");
        if (nextState === "thinking") {
          stopPlayback();
          setActiveSpeaker((prev) => prev || "alexander");
        } else if (nextState === "paused") {
          clearSpeechTimeout();
          audioRef.current?.pause();
          void webAudioCtxRef.current?.suspend().catch(() => undefined);
          setIsSpeaking(false);
        }
        setSessionState(nextState);
        setStatus(STATE_LABELS[nextState] ?? nextState);
      }
    }).then((id) => {
      if (cancelled) return;
      setSessionId(id);
      setSessionState("connected");
      setStatus(STATE_LABELS.connected);
      void sessionApi.getProgress(id).then((progress) => {
        if (!cancelled) {
          setPlanBlocks(progress.blocks);
          setProgressPercent(progress.progress_percent);
        }
      }).catch(() => undefined);
    }).catch((error: Error) => {
      if (!cancelled) {
        setSessionState("error");
        setStatus(error.message);
      }
    });

    return () => {
      mountedRef.current = false;
      cancelled = true;
      isRecordingRef.current = false;
      voiceRequestIdRef.current += 1;
      recorderRef.current?.cancel();
      recorderRef.current = null;
      stopPlayback();
      sessionApi.disconnect();
    };
  }, [clearSpeechTimeout, courseId, speakUtterance, stopPlayback]);

  function ask() {
    const trimmed = question.trim();
    if (!sessionId || !trimmed) return;
    stopPlayback();
    setLastVoiceQuery(null);
    setQuiz(null);
    if (!sessionApi.sendText(sessionId, trimmed)) {
      setSessionState("error");
      setStatus("Соединение с сессией потеряно — откройте курс заново");
      return;
    }
    setSessionState("thinking");
    setStatus("Отправляем вопрос…");
    setQuestion("");
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      ask();
    }
  }

  const stopAndTranscribeVoice = useCallback(async () => {
    const handle = recorderRef.current;
    recorderRef.current = null;
    isRecordingRef.current = false;
    setIsRecording(false);
    if (!handle || !sessionId) return;

    const requestId = ++voiceRequestIdRef.current;
    setIsTranscribing(true);
    setSessionState("thinking");
    setStatus("Распознаём голосовой вопрос…");
    try {
      const recorded = await handle.stop();
      if (!mountedRef.current || voiceRequestIdRef.current !== requestId) return;
      const form = new FormData();
      form.append("audio", recorded.blob, recorded.filename);
      const response = await fetch("/api/voice/transcribe", { method: "POST", body: form });
      if (!mountedRef.current || voiceRequestIdRef.current !== requestId) return;
      if (!response.ok) {
        const errBody = await response.json().catch(() => null) as { detail?: string } | null;
        throw new Error(errBody?.detail || "Сервис распознавания речи недоступен");
      }
      const data = await response.json() as { text?: string; provider?: string };
      if (!mountedRef.current || voiceRequestIdRef.current !== requestId) return;
      if (data.provider === "stub") {
        setSessionState("active");
        setStatus("Включена заглушка STT (STT_PROVIDER=stub) — настройте Yandex SpeechKit");
        return;
      }
      const recognized = (data.text ?? "").trim();
      if (!recognized) {
        setSessionState("active");
        setStatus("Речь не распознана, попробуйте ещё раз");
        return;
      }
      setLastVoiceQuery(recognized);
      setStatus(`Распознано: «${recognized}»`);
      if (!sessionApi.sendAudioText(sessionId, recognized)) {
        setSessionState("error");
        setStatus("Соединение с сессией потеряно — откройте курс заново");
      }
    } catch (error) {
      if (!mountedRef.current || voiceRequestIdRef.current !== requestId) return;
      setSessionState("active");
      setStatus(error instanceof Error ? error.message : "Не удалось распознать голос");
    } finally {
      if (voiceRequestIdRef.current === requestId) {
        setIsTranscribing(false);
      }
    }
  }, [sessionId]);

  async function handleVoiceToggle() {
    if (!sessionId || isTranscribing) return;

    if (!isRecordingRef.current) {
      if (isSpeaking || sessionState === "thinking") {
        stopPlayback();
        sessionApi.interrupt(sessionId);
      }
      setLastVoiceQuery(null);
      setQuiz(null);
      try {
        isRecordingRef.current = true;
        const handle = await startMicRecording(() => {
          if (isRecordingRef.current) {
            void stopAndTranscribeVoice();
          }
        }, 25000);
        if (!mountedRef.current || !isRecordingRef.current) {
          handle.cancel();
          return;
        }
        recorderRef.current = handle;
        setIsRecording(true);
        setSessionState("listening");
        setStatus(STATE_LABELS.listening);
      } catch (error) {
        isRecordingRef.current = false;
        setSessionState("active");
        setStatus(error instanceof Error ? error.message : "Нет доступа к микрофону");
      }
      return;
    }

    await stopAndTranscribeVoice();
  }

  async function handleOpenQuiz() {
    if (!sessionId || isQuizBusy) return;
    setIsQuizBusy(true);
    try {
      const next = await sessionApi.getQuiz(sessionId);
      setQuiz(next);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Не удалось загрузить мини-тест");
    } finally {
      setIsQuizBusy(false);
    }
  }

  async function handleSubmitQuiz(option: string) {
    if (!sessionId || !quiz || isQuizBusy) return;
    setIsQuizBusy(true);
    try {
      const result = await sessionApi.submitQuizAnswer(sessionId, quiz.id, option);
      setPlanBlocks(result.plan.blocks);
      setProgressPercent(result.plan.progress_percent);
      setCitations([]);
      setQuiz(null);
      speakUtterance(
        result.assistant_reply.text,
        result.assistant_reply.speaker_id,
        result.assistant_reply.emotion,
      );
      setStatus(result.assessment.feedback);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Не удалось проверить ответ");
    } finally {
      setIsQuizBusy(false);
    }
  }

  function handleInterrupt() {
    if (!sessionId) return;
    voiceRequestIdRef.current += 1;
    setIsTranscribing(false);
    if (isRecordingRef.current) {
      isRecordingRef.current = false;
      recorderRef.current?.cancel();
      recorderRef.current = null;
      setIsRecording(false);
    }
    stopPlayback();
    setSessionState("interrupted");
    setStatus("Прерываем ответ…");
    sessionApi.interrupt(sessionId);
  }

  function handlePause() {
    if (!sessionId) return;
    clearSpeechTimeout();
    audioRef.current?.pause();
    void webAudioCtxRef.current?.suspend().catch(() => undefined);
    setIsSpeaking(false);
    sessionApi.pause(sessionId);
  }

  function handleResume() {
    if (!sessionId) return;
    if (audioRef.current && audioRef.current.paused && !audioRef.current.ended) {
      void audioRef.current.play().catch(() => {
        setIsSpeaking(false);
      });
    } else if (webAudioCtxRef.current && webAudioCtxRef.current.state === "suspended") {
      void webAudioCtxRef.current.resume().then(() => {
        setIsSpeaking(true);
      }).catch(() => {
        setIsSpeaking(false);
      });
    }
    sessionApi.resume(sessionId);
  }

  const activeBlock = planBlocks.find((block) => block.status === "active");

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
          <div className="stage-progress-wrap">
            {activeBlock && <span className="progress-block-title">{activeBlock.title}</span>}
            <div className="stage-progress" aria-label={`Прогресс ${progressPercent}%`}>
              {(planBlocks.length ? planBlocks : [
                { id: "1", title: "1", status: "active" },
                { id: "2", title: "2", status: "pending" },
                { id: "3", title: "3", status: "pending" },
              ]).map((block) => (
                <span
                  key={block.id}
                  title={`${block.title} (${block.status})`}
                  className={
                    block.status === "completed"
                      ? "done"
                      : block.status === "active"
                        ? "current"
                        : ""
                  }
                />
              ))}
            </div>
            <span className="progress-pct">{progressPercent}%</span>
          </div>
        </div>

        <div className="presenters">
          <div className={`presenter${activeSpeaker === "ekaterina" ? " active" : ""}`}>
            <AvatarStage
              speakerId="ekaterina"
              speaking={isSpeaking && activeSpeaker === "ekaterina"}
              emotion={activeSpeaker === "ekaterina" ? emotion : "neutral"}
              sessionState={sessionState}
              isActiveSpeaker={activeSpeaker === "ekaterina"}
            />
            <strong>Екатерина</strong><small>Модератор</small>
          </div>
          <div className="session-dialog">
            <span className="dialog-label">Текущая тема</span>
            <h1>{courseTitle}</h1>
            {lastVoiceQuery && (
              <div className="voice-transcript" aria-label="Распознанный голосовой вопрос">
                Вы спросили: «{lastVoiceQuery}»
              </div>
            )}
            {subtitleSegments.length > 0 ? (
              <div className="session-subtitles" role="status" aria-live="polite" aria-label="Субтитры ведущего">
                <span className="subtitle-counter">{subtitleIndex + 1} / {subtitleSegments.length}</span>
                <p>{subtitleSegments[subtitleIndex]}</p>
              </div>
            ) : <p>Разберём ключевые идеи занятия и сразу проверим понимание.</p>}

            {quiz && (
              <div className="quiz-card" role="region" aria-label="Мини-тест понимания">
                <strong>{quiz.text}</strong>
                <div className="quiz-options">
                  {quiz.options.map((option) => (
                    <button
                      key={option}
                      type="button"
                      className="quiz-option"
                      disabled={isQuizBusy}
                      onClick={() => void handleSubmitQuiz(option)}
                    >
                      {option}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {citations.length > 0 && (
              <div className="session-citations" aria-label="Источники ответа">
                <div className="citation-chips">
                  {citations.map((item, index) => (
                    <button
                      key={`${item.source_id}-${item.locator}-${index}`}
                      type="button"
                      className={`citation-chip${expandedCitation === index ? " selected" : ""}`}
                      onClick={() => setExpandedCitation(expandedCitation === index ? null : index)}
                    >
                      <BookOpen size={13} />
                      <span>{item.filename || "Материал курса"} · {item.locator}</span>
                    </button>
                  ))}
                </div>
                {expandedCitation !== null && citations[expandedCitation]?.excerpt && (
                  <div className="citation-excerpt">
                    {citations[expandedCitation].excerpt}
                  </div>
                )}
              </div>
            )}
          </div>
          <div className={`presenter${activeSpeaker === "alexander" ? " active" : ""}`}>
            <AvatarStage
              speakerId="alexander"
              speaking={isSpeaking && activeSpeaker === "alexander"}
              emotion={activeSpeaker === "alexander" ? emotion : "neutral"}
              sessionState={sessionState}
              isActiveSpeaker={activeSpeaker === "alexander"}
            />
            <strong>Александр</strong><small>Эксперт</small>
          </div>
        </div>

        <div className="session-controls">
          <button className="round-control" onClick={handleInterrupt} disabled={!sessionId} aria-label="Перебить" title="Перебить"><RotateCcw size={18} /></button>
          <button className="round-control" onClick={handlePause} disabled={!sessionId} aria-label="Пауза" title="Пауза"><Pause size={18} /></button>
          <button
            className={`voice-control${isRecording ? " recording" : ""}`}
            onClick={() => void handleVoiceToggle()}
            disabled={!sessionId || isTranscribing}
            aria-label={isRecording ? "Остановить запись" : "Задать вопрос голосом"}
          >
            {isRecording ? <Square size={16} /> : <Mic size={17} />}
            <span>{isRecording ? "Стоп" : isTranscribing ? "…" : "Голос"}</span>
          </button>
          <button className="ask-control" onClick={ask} disabled={!sessionId || !question.trim()}><Send size={17} /> Спросить</button>
          <button className="quiz-control" onClick={() => void handleOpenQuiz()} disabled={!sessionId || isQuizBusy} title="Проверить понимание">
            <CheckCircle2 size={17} /> Мини-тест
          </button>
          <button className="round-control" onClick={handleResume} disabled={!sessionId} aria-label="Продолжить" title="Продолжить"><Play size={18} /></button>
        </div>

        <div className="question-box">
          <textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Задайте вопрос по материалу занятия… (Enter — отправить)"
          />
        </div>
      </section>
    </main>
  );
}
