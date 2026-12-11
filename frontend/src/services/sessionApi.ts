export type SessionEventHandler = (event: Record<string, unknown>) => void;

class SessionApi {
  private socket: WebSocket | null = null;

  private get apiUrl(): string {
    return "";
  }

  private get wsUrl(): string {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001";
    const protocol = apiUrl.startsWith("https:") ? "wss:" : "ws:";
    return `${protocol}//${apiUrl.replace(/^https?:/, "")}`;
  }
  private activeGenerationId: string | null = null;

  async start(courseId: string, onEvent: SessionEventHandler): Promise<string> {
    const response = await fetch(`${this.apiUrl}/api/sessions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ course_id: courseId }),
    });
    if (!response.ok) throw new Error("Не удалось создать учебную сессию");

    const session = await response.json() as { id: string };
    this.socket = new WebSocket(`${this.wsUrl}/api/sessions/${session.id}/ws`);
    this.socket.onmessage = (message) => {
      const event = JSON.parse(message.data) as Record<string, unknown> & {
        generation_id?: string;
      };
      if (event.generation_id && event.generation_id !== this.activeGenerationId) {
        this.activeGenerationId = event.generation_id;
      }
      onEvent(event);
    };
    await new Promise<void>((resolve, reject) => {
      if (!this.socket) return reject(new Error("WebSocket не создан"));
      this.socket.onopen = () => resolve();
      this.socket.onerror = () => reject(new Error("Не удалось подключиться к сессии"));
    });
    return session.id;
  }

  sendText(sessionId: string, text: string): void {
    this.socket?.send(JSON.stringify({
      type: "user.text",
      session_id: sessionId,
      payload: { text },
    }));
  }

  interrupt(sessionId: string): void {
    this.socket?.send(JSON.stringify({ type: "session.interrupt", session_id: sessionId, payload: {} }));
  }

  pause(sessionId: string): void {
    this.socket?.send(JSON.stringify({ type: "session.pause", session_id: sessionId, payload: {} }));
  }

  resume(sessionId: string): void {
    this.socket?.send(JSON.stringify({ type: "session.resume", session_id: sessionId, payload: {} }));
  }

  disconnect(): void {
    this.socket?.close();
    this.socket = null;
  }
}

export const sessionApi = new SessionApi();
