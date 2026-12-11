import { API_BASE } from './apiBase';

export type SkillCommand = {
  request_id: string;
  source: string;
  skill: string;
  requires_confirmation: boolean;
  object_name: string;
  destination: string;
  has_detection: boolean;
  detection_header: { frame_id: string; stamp: { sec: number; nanosec: number } };
  detection_index: number;
  detection_class: string;
};

export type Review = {
  confirmation_id: string;
  command: SkillCommand;
  state: string;
  reason: string;
  expires_at_ms: number;
};

type Task = Pick<Review, 'command' | 'state' | 'reason'> & { updated_at_ms: number };
type Section<T> = { available: boolean; items: T[]; error: string };

export type SkillReviewState = {
  pending: Section<Review>;
  history: Section<Task>;
  decisions: Review[];
  operator_controls: boolean;
  server_time_ms: number;
};

export type OperatorDecision = 'approve' | 'reject';

export async function getSkillReview(signal: AbortSignal): Promise<SkillReviewState> {
  const response = await fetch(`${API_BASE}/api/ai/skills`, { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('AI task status is unavailable.');
  return response.json();
}

export async function decideSkillReview(
  id: string,
  decision: OperatorDecision,
): Promise<{ accepted: boolean; reason: string }> {
  const response = await fetch(`${API_BASE}/api/ai/confirmations/${encodeURIComponent(id)}/decision`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision }),
  });
  const reply = await response.json();
  if (!response.ok) throw new Error(reply.error?.message || 'The review service did not respond.');
  return reply;
}
