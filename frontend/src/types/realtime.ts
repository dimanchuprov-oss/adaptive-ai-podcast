export type RealtimeEvent = {
  type: string;
  session_id?: string;
  generation_id?: string;
  payload: Record<string, unknown>;
};
