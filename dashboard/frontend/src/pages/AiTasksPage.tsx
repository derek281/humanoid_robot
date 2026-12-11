import { useEffect, useRef, useState } from 'react';
import { decideSkillReview, getSkillReview } from '../skillReviewApi';
import type { OperatorDecision, Review, SkillCommand, SkillReviewState } from '../skillReviewApi';
import '../styles/pages/aiTasks.css';

const skillNames: Record<string, string> = {
  stop_motion: 'Stop motion',
  look_at_object: 'Look at object',
  grasp_object: 'Grasp object',
  handover: 'Hand over object',
  walk_to: 'Walk to destination',
};

const reasonLabels: Record<string, string> = {
  approval_in_progress: 'Recording approval in task memory',
  candidate_mismatch: 'Task memory has a different command',
  confirmation_expired: 'Review window expired',
  not_pending: 'This review is closed',
  operator_approved: 'Operator approved',
  operator_rejected: 'Operator rejected',
  pending_limit: 'Review queue is full',
  task_memory_timeout: 'Task memory did not respond in time',
  task_memory_unavailable: 'Task memory is offline',
  task_not_found: 'Task memory has not recorded this candidate yet',
  task_not_proposed: 'This task already has a decision or outcome',
};

const stateLabels: Record<string, string> = {
  proposed: 'Proposed',
  pending: 'Pending',
  approved: 'Released',
  confirmed: 'Confirmed',
  rejected: 'Rejected',
  expired: 'Expired',
  failed: 'Failed',
  bypassed: 'Released',
  canceled: 'Canceled',
  running: 'Running',
  succeeded: 'Succeeded',
};

function reasonText(reason: string) {
  return reasonLabels[reason] ?? reason.replaceAll('_', ' ');
}

function CommandSummary({ command }: { command: SkillCommand }) {
  const target = command.destination || command.object_name;
  return (
    <div className="ai-task-summary">
      <strong>{skillNames[command.skill] ?? command.skill}</strong>
      {target && <span className="ai-task-target">{target}</span>}
      <small>{command.source} / {command.request_id}</small>
    </div>
  );
}

function StateBadge({ state }: { state: string }) {
  return <span className="ai-task-state" data-state={state}>{stateLabels[state] ?? state}</span>;
}

export function AiTasksPage() {
  const [snapshot, setSnapshot] = useState<SkillReviewState | null>(null);
  const [offline, setOffline] = useState(false);
  const [feedback, setFeedback] = useState<{ error: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState<string | null>(null);
  const sending = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    let timer: number;
    async function poll() {
      try {
        const state = await getSkillReview(controller.signal);
        if (controller.signal.aborted) return;
        setSnapshot(state);
        setOffline(false);
      } catch {
        if (controller.signal.aborted) return;
        setOffline(true);
      }
      timer = window.setTimeout(poll, 1100);
    }
    void poll();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, []);

  async function decide(review: Review, decision: OperatorDecision) {
    if (sending.current) return;
    sending.current = true;
    setBusy(review.confirmation_id);
    setFeedback(null);
    try {
      const reply = await decideSkillReview(review.confirmation_id, decision);
      if (!reply.accepted) {
        setFeedback({ error: true, text: reasonText(reply.reason) });
      } else {
        setSubmitted(review.confirmation_id);
        setFeedback({
          error: false,
          text: decision === 'approve'
            ? 'Approval submitted. Check the decision result below.'
            : 'Review rejected.',
        });
      }
    } catch (error) {
      setFeedback({ error: true, text: error instanceof Error ? error.message : 'Decision failed.' });
    } finally {
      setBusy(null);
      sending.current = false;
    }
  }

  const pending = snapshot?.pending;
  const history = snapshot?.history;
  const canDecide = !offline && Boolean(snapshot?.operator_controls && pending?.available);
  const decisions = snapshot?.decisions ?? [];

  return (
    <div className="ai-task-page">
      <header className="ai-task-heading">
        <h2>AI Tasks</h2>
        {pending?.available && !offline && (
          <span className="ai-task-count">{pending.items.length} awaiting review</span>
        )}
      </header>
      {offline && <p className="ai-task-notice is-error" role="alert">Dashboard API unavailable.</p>}
      {snapshot && !snapshot.operator_controls && (
        <p className="ai-task-notice">Open this dashboard on localhost to submit decisions.</p>
      )}
      {feedback && (
        <p className={`ai-task-notice${feedback.error ? ' is-error' : ''}`} role="status">
          {feedback.text}
        </p>
      )}

      <div className="ai-task-layout">
        <section className="card ai-task-card" aria-labelledby="pending-reviews">
          <h3 id="pending-reviews">Pending reviews</h3>
          {!snapshot && !offline && <p className="hint">Loading reviews…</p>}
          {pending && !pending.available && <p className="hint">{pending.error}</p>}
          {pending?.available && pending.items.length === 0 && (
            <p className="hint">No skills awaiting review.</p>
          )}
          {pending?.items.map((review) => {
            const seconds = Math.max(0, Math.ceil(
              (review.expires_at_ms - (snapshot?.server_time_ms ?? 0)) / 1000,
            ));
            const submittedForReview = submitted === review.confirmation_id && !review.reason;
            const disabled = !canDecide || Boolean(busy) || seconds === 0 || submittedForReview;
            return (
              <article className="ai-task-review" key={review.confirmation_id}>
                <div className="ai-task-review-top">
                  <CommandSummary command={review.command} />
                  <span className="ai-task-deadline">{seconds}s left</span>
                </div>
                {review.command.has_detection && (
                  <p className="ai-task-detail">
                    Detection #{review.command.detection_index} · {review.command.detection_class}
                    {' · '}{review.command.detection_header.frame_id}
                  </p>
                )}
                {review.reason && <p className="hint">{reasonText(review.reason)}</p>}
                <div className="ai-task-actions">
                  <button className="button danger" disabled={disabled} onClick={() => void decide(review, 'reject')}>
                    Reject
                  </button>
                  <button className="button primary" disabled={disabled} onClick={() => void decide(review, 'approve')}>
                    Approve
                  </button>
                </div>
              </article>
            );
          })}
        </section>

        <section className="card ai-task-card" aria-labelledby="task-history">
          <h3 id="task-history">Task history</h3>
          {!snapshot && !offline && <p className="hint">Loading task history…</p>}
          {history && !history.available && <p className="hint">{history.error}</p>}
          {history?.available && history.items.length === 0 && <p className="hint">No recorded tasks.</p>}
          {history?.items.map((task) => (
            <article className="ai-task-row" key={JSON.stringify([task.command.source, task.command.request_id])}>
              <div>
                <CommandSummary command={task.command} />
                {task.reason && <p className="ai-task-detail">{reasonText(task.reason)}</p>}
              </div>
              <div className="ai-task-row-status">
                <StateBadge state={task.state} />
                <small>{new Date(task.updated_at_ms).toLocaleTimeString()}</small>
              </div>
            </article>
          ))}
        </section>

        {decisions.length > 0 && (
          <section className="card ai-task-card ai-task-decisions" aria-labelledby="review-results">
            <h3 id="review-results">Review results</h3>
            {decisions.map((review, index) => (
              <article className="ai-task-row" key={`${review.confirmation_id}-${index}`}>
                <div>
                  <CommandSummary command={review.command} />
                  {review.reason && <p className="ai-task-detail">{reasonText(review.reason)}</p>}
                </div>
                <StateBadge state={review.state} />
              </article>
            ))}
          </section>
        )}
      </div>
    </div>
  );
}
