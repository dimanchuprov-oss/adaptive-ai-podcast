export const sessionApi = {
  async sendText(courseId: string, text: string): Promise<void> {
    // TODO: open WebSocket, send user.text, discard stale generation events.
    void courseId; void text;
  },
};
