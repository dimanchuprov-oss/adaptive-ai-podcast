export type SessionEventHandler = (event: Record<string, unknown>) => void;

class SessionApi {
  private socket: WebSocket | null = null;

  private get apiUrl(): string {
    return "";
  }

  private get wsUrl(): string {
    const apiUrl = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
    const protocol = apiUrl.startsWith("https:") ? "wss:" : "ws:";
    const host = apiUrl.replace(/^https?:\/\//, "");
    return `${protocol}//${host}`;
  }
  private activeGenerationId: string | null = null;
  private cancelledGenerationIds = new Set<string>();
  private connectionAttemptId = 0;

  async start(courseId: string, onEvent: SessionEventHandler): Promise<string> {
    this.disconnect();
    const attemptId = ++this.connectionAttemptId;
    this.activeGenerationId = null;
    this.cancelledGenerationIds.clear();

    const response = await fetch(`${this.apiUrl}/api/sessions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ course_id: courseId }),
    });
    if (this.connectionAttemptId !== attemptId) {
      throw new Error("Подключение отменено");
    }
    if (!response.ok) throw new Error("Не удалось создать учебную сессию");

    const session = await response.json() as { id: string };
    if (this.connectionAttemptId !== attemptId) {
      throw new Error("Подключение отменено");
    }

    const socket = new WebSocket(`${this.wsUrl}/api/sessions/${session.id}/ws`);
    this.socket = socket;
    socket.onmessage = (message) => {
      if (this.connectionAttemptId !== attemptId) return;
      const event = JSON.parse(message.data) as Record<string, unknown> & {
        type?: string;
        generation_id?: string;
      };
      if (
        event.type !== "session.interrupted" &&
        event.generation_id &&
        this.cancelledGenerationIds.has(event.generation_id)
      ) {
        return;
      }
      if (
        event.type !== "session.interrupted" &&
        event.generation_id &&
        event.generation_id !== this.activeGenerationId
      ) {
        this.activeGenerationId = event.generation_id;
      }
      onEvent(event);
    };
    socket.onclose = (closeEvent) => {
      if (this.connectionAttemptId !== attemptId) return;
      if (this.socket === socket) {
        this.socket = null;
      }
      if (!closeEvent.wasClean) {
        onEvent({
          type: "session.error",
          session_id: session.id,
          payload: { detail: "Соединение с сессией потеряно" },
        });
      }
    };
    await new Promise<void>((resolve, reject) => {
      socket.onopen = () => {
        if (this.connectionAttemptId !== attemptId) {
          socket.close();
          reject(new Error("Подключение отменено"));
          return;
        }
        resolve();
      };
      socket.onerror = () => reject(new Error("Не удалось подключиться к сессии"));
    });
    return session.id;
  }

  private safeSend(payload: Record<string, unknown>): boolean {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
      return false;
    }
    this.socket.send(JSON.stringify(payload));
    return true;
  }

  sendText(sessionId: string, text: string): boolean {
    return this.safeSend({
      type: "user.text",
      session_id: sessionId,
      payload: { text },
    });
  }

  sendAudioText(sessionId: string, text: string): boolean {
    return this.safeSend({
      // The audio has already been transcribed by /api/voice/transcribe.
      // From this point on it is the same text question as keyboard input.
      // Sending it as user.audio.finish makes the voice path dependent on a
      // separate event contract and can cause the assistant to ignore it.
      type: "user.text",
      session_id: sessionId,
      payload: { text, input_mode: "voice" },
    });
  }

  async getProgress(sessionId: string): Promise<{
    plan_version: number;
    progress_percent: number;
    blocks: Array<{ id: string; title: string; status: string; reason?: string }>;
  }> {
    const response = await fetch(`${this.apiUrl}/api/sessions/${sessionId}/progress`);
    if (!response.ok) throw new Error("Не удалось получить прогресс");
    return response.json();
  }

  async getQuiz(sessionId: string): Promise<{
    id: string;
    block_id: string;
    text: string;
    options: string[];
  }> {
    const response = await fetch(`${this.apiUrl}/api/sessions/${sessionId}/quiz`);
    if (!response.ok) throw new Error("Не удалось загрузить мини-тест");
    return response.json();
  }

  async submitQuizAnswer(
    sessionId: string,
    questionId: string,
    answer: string,
  ): Promise<{
    assessment: { question_id: string; correct: boolean; feedback: string };
    plan: {
      version: number;
      blocks: Array<{ id: string; title: string; status: string; reason?: string }>;
      progress_percent: number;
    };
    assistant_reply: { speaker_id: string; text: string; emotion: string };
  }> {
    const response = await fetch(`${this.apiUrl}/api/sessions/${sessionId}/quiz/answers`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_id: questionId, answer }),
    });
    if (!response.ok) throw new Error("Не удалось отправить ответ на мини-тест");
    return response.json();
  }

  interrupt(sessionId: string): boolean {
    const generationId = this.activeGenerationId;
    if (generationId) {
      this.cancelledGenerationIds.add(generationId);
      this.activeGenerationId = null;
    }
    return this.safeSend({
      type: "session.interrupt",
      session_id: sessionId,
      generation_id: generationId,
      payload: {},
    });
  }

  pause(sessionId: string): boolean {
    return this.safeSend({ type: "session.pause", session_id: sessionId, payload: {} });
  }

  resume(sessionId: string): boolean {
    return this.safeSend({ type: "session.resume", session_id: sessionId, payload: {} });
  }

  disconnect(): void {
    this.connectionAttemptId += 1;
    this.activeGenerationId = null;
    this.socket?.close();
    this.socket = null;
  }
}

export const sessionApi = new SessionApi();
