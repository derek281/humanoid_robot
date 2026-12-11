"""Review typed skill candidates and release approved commands to Layer 07."""

from collections import deque
from dataclasses import dataclass
import math
import time
from uuid import uuid4

from humanoid_skill_interfaces.msg import SkillCommand, SkillConfirmation, TaskRecord
from humanoid_skill_interfaces.srv import (
    DecideSkillConfirmation,
    GetPendingConfirmations,
    UpdateTaskMemory,
)
from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.task import Future


CONFIRMATION_SKILLS = frozenset(('walk_to', 'grasp_object', 'handover'))
OBJECT_SKILLS = frozenset(('look_at_object', 'grasp_object', 'handover'))
MEMORY_TIMEOUT_SEC = 3.0


def has_text(value, limit):
    """Check bounded nonblank text used in the review."""
    return 0 < len(value) <= limit and value.isprintable() and bool(value.strip())


def valid_candidate(command):
    """Check the known skill's arguments and identifiers before reviewing it."""
    if not has_text(command.source, 128) or not has_text(command.request_id, 128):
        return False
    if command.skill == 'stop_motion':
        return not (command.has_detection or command.destination or command.object_name)
    if command.skill == 'walk_to':
        return (not command.has_detection and not command.object_name
                and has_text(command.destination, 256))
    if command.skill not in OBJECT_SKILLS or not command.has_detection or command.destination:
        return False
    stamp = command.detection_header.stamp
    return (
        has_text(command.object_name, 512) and has_text(command.detection_class, 128)
        and has_text(command.detection_header.frame_id, 128)
        and stamp.sec >= 0 and stamp.nanosec < 10**9 and bool(stamp.sec or stamp.nanosec)
    )


def needs_confirmation(command):
    """Apply the decoder flag and the known risky skill policy."""
    return command.requires_confirmation or command.skill in CONFIRMATION_SKILLS


@dataclass
class PendingConfirmation:
    """One review tied to an immutable candidate and a steady-clock deadline."""

    event: SkillConfirmation
    deadline: float
    approval: Future | None = None
    memory_deadline: float = 0.0


class HumanConfirmationNode(Node):
    """Collect operator decisions without sending actuator commands."""

    def __init__(self):
        """Set up review services, a steady clock, and the task memory connection."""
        super().__init__('human_confirmation_node')
        read_only = ParameterDescriptor(read_only=True)
        self.timeout = self.declare_parameter('confirmation_timeout_sec', 30.0, read_only).value
        self.max_pending = self.declare_parameter('max_pending', 32, read_only).value
        if (not math.isfinite(self.timeout) or not 0 < self.timeout <= 3600
                or not 1 <= self.max_pending <= 256):
            raise ValueError('Expected a positive review timeout and bounded pending capacity')

        self.pending = {}
        self.recent = deque(maxlen=512)
        self.audit = []
        self.ready = self.create_publisher(SkillCommand, '/skills/command_ready', 10)
        self.status = self.create_publisher(SkillConfirmation, '/ai/confirmation/status', 20)
        self.memory = self.create_client(UpdateTaskMemory, '/ai/task_memory/update')
        self.create_subscription(SkillCommand, '/skills/command_candidate', self.on_candidate, 10)
        self.create_service(DecideSkillConfirmation, '/ai/confirmation/decide', self.on_decision)
        self.create_service(
            GetPendingConfirmations, '/ai/confirmation/pending', self.on_list_pending,
        )
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(0.05, self.advance, clock=steady)

    def on_candidate(self, command):
        """Forward a permitted bypass or create a unique operator review."""
        if not valid_candidate(command):
            self.status.publish(SkillConfirmation(
                command=command, state=SkillConfirmation.FAILED, reason='invalid_candidate',
            ))
            return
        identity = command.source, command.request_id
        if identity in self.recent or any(
            identity == (entry.event.command.source, entry.event.command.request_id)
            for entry in self.pending.values()
        ):
            return
        self.recent.append(identity)
        if not needs_confirmation(command):
            self.ready.publish(command)
            self.status.publish(SkillConfirmation(
                command=command, state=SkillConfirmation.BYPASSED,
            ))
            return
        if len(self.pending) >= self.max_pending:
            self.status.publish(SkillConfirmation(
                command=command, state=SkillConfirmation.FAILED, reason='pending_limit',
            ))
            self.record_rejection(command, 'confirmation_queue_full')
            return

        event = SkillConfirmation(
            confirmation_id=uuid4().hex, command=command, state=SkillConfirmation.PENDING,
            expires_at_ns=time.time_ns() + round(self.timeout * 1_000_000_000),
        )
        self.pending[event.confirmation_id] = PendingConfirmation(
            event=event, deadline=time.monotonic() + self.timeout,
        )
        self.status.publish(event)

    def on_list_pending(self, _request, response):
        """Return still-open reviews for an operator who joins after publication."""
        now = time.monotonic()
        response.requests = [
            entry.event for entry in self.pending.values() if now < entry.deadline
        ]
        return response

    def on_decision(self, request, response):
        """Accept a decision for the active review without blocking ROS callbacks."""
        if request.decision not in ('approve', 'reject'):
            response.reason = 'invalid_decision'
            return response
        entry = self.pending.get(request.confirmation_id)
        if entry is None:
            response.reason = 'not_pending'
            return response
        now = time.monotonic()
        if now >= entry.deadline:
            self.expire(entry)
            response.reason = 'review_expired'
            return response
        if entry.approval is not None:
            response.reason = 'approval_in_progress'
            return response
        if request.decision == 'reject':
            self.finish(entry, SkillConfirmation.REJECTED, 'operator_rejected')
            self.record_rejection(entry.event.command, 'operator_rejected')
            response.accepted, response.reason = True, 'rejected'
            return response

        entry.approval = self.update_memory(
            entry.event.command, TaskRecord.CONFIRMED, 'operator_approved',
        )
        if entry.approval is None:
            response.reason = 'task_memory_unavailable'
            return response
        entry.memory_deadline = now + MEMORY_TIMEOUT_SEC
        response.accepted, response.reason = True, 'approval_submitted'
        return response

    def update_memory(self, command, state, reason):
        """Request a transactional transition for this exact proposed command."""
        if not self.memory.service_is_ready():
            return None
        return self.memory.call_async(UpdateTaskMemory.Request(
            source=command.source, request_id=command.request_id, state=state, reason=reason,
            verify_candidate=True, expected_candidate=command,
        ))

    def record_rejection(self, command, reason):
        """Log a denial in task memory when the service is available."""
        if len(self.audit) < self.max_pending:
            future = self.update_memory(command, TaskRecord.REJECTED, reason)
            if future is not None:
                self.audit.append((future, time.monotonic() + MEMORY_TIMEOUT_SEC))
                return
        self.log_audit_failure(reason)

    def log_audit_failure(self, reason):
        """Make an unrecorded denial visible in the node log."""
        self.get_logger().warning(f'Could not record confirmation denial: {reason}',
                                  throttle_duration_sec=5.0)

    def cancel_request(self, future):
        """Forget a memory call so a late response cannot release a command."""
        self.memory.remove_pending_request(future)
        future.cancel()

    def expire(self, entry):
        """Close the review and record the timeout when no approval is in flight."""
        if entry.approval is not None:
            self.cancel_request(entry.approval)
        else:
            self.record_rejection(entry.event.command, 'confirmation_expired')
        self.finish(entry, SkillConfirmation.EXPIRED, 'confirmation_expired')

    def advance(self):
        """Apply completed memory updates and expire reviews on the steady clock."""
        now = time.monotonic()
        for entry in tuple(self.pending.values()):
            if now >= entry.deadline:
                self.expire(entry)
            elif entry.approval is not None:
                if now >= entry.memory_deadline:
                    self.cancel_request(entry.approval)
                    self.finish(entry, SkillConfirmation.FAILED, 'task_memory_timeout')
                elif entry.approval.done():
                    self.complete_approval(entry)
        for future, deadline in tuple(self.audit):
            if future.done():
                result = future.result()
                if not result.accepted:
                    self.log_audit_failure(result.reason)
            elif now >= deadline:
                self.cancel_request(future)
                self.log_audit_failure('task_memory_timeout')
            else:
                continue
            self.audit.remove((future, deadline))

    def complete_approval(self, entry):
        """Release the original command only after an acknowledged memory transition."""
        if time.monotonic() >= entry.deadline:
            self.expire(entry)
            return
        result = entry.approval.result()
        if result.accepted and result.reason == 'updated':
            self.ready.publish(entry.event.command)
            self.finish(entry, SkillConfirmation.APPROVED, 'operator_approved')
        elif result.reason == 'task_not_found':
            entry.approval = None
            entry.event.reason = result.reason
            self.status.publish(entry.event)
        else:
            self.finish(entry, SkillConfirmation.FAILED, result.reason)

    def finish(self, entry, state, reason):
        """Remove a review and publish its terminal status."""
        del self.pending[entry.event.confirmation_id]
        entry.event.state, entry.event.reason = state, reason
        self.status.publish(entry.event)


def main(args=None):
    """Run the confirmation node."""
    rclpy.init(args=args)
    node = HumanConfirmationNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
