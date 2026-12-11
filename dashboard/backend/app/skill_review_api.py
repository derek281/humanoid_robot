"""Expose the Layer 08 review workflow to the local operator dashboard."""

from collections import deque
from ipaddress import ip_address
from threading import Event, Lock, Thread
import time
from typing import Literal

from fastapi import HTTPException, Path, Request
from pydantic import BaseModel


class ReviewUnavailable(RuntimeError):
    """A ROS interface or response was unavailable."""


class OperatorDecision(BaseModel):
    decision: Literal['approve', 'reject']


class SkillReviewClient:
    """Keep ROS service clients and recent confirmation events in one executor."""

    def __init__(self):
        import rclpy
        from humanoid_skill_interfaces.msg import SkillConfirmation
        from humanoid_skill_interfaces.srv import (
            DecideSkillConfirmation,
            GetPendingConfirmations,
            GetTaskMemory,
        )
        from rclpy.context import Context
        from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
        from rclpy.signals import SignalHandlerOptions
        from rosidl_runtime_py.convert import message_to_ordereddict

        self._convert = message_to_ordereddict
        self._events = deque(maxlen=20)
        self._events_lock = Lock()
        self._context = Context()
        rclpy.init(args=[], context=self._context, signal_handler_options=SignalHandlerOptions.NO)
        self._node = rclpy.create_node('dashboard_skill_review', context=self._context)
        self._pending = self._node.create_client(
            GetPendingConfirmations, '/ai/confirmation/pending',
        )
        self._decision = self._node.create_client(DecideSkillConfirmation, '/ai/confirmation/decide')
        self._memory = self._node.create_client(GetTaskMemory, '/ai/task_memory/get')
        self._node.create_subscription(
            SkillConfirmation, '/ai/confirmation/status', self._on_status, 20,
        )
        self._executor = SingleThreadedExecutor(context=self._context)
        self._executor.add_node(self._node)

        def spin():
            try:
                self._executor.spin()
            except ExternalShutdownException:
                pass

        self._thread = Thread(target=spin, name='dashboard_skill_review', daemon=True)
        self._thread.start()

    @staticmethod
    def _call(client, request):
        if not client.wait_for_service(timeout_sec=0.35):
            raise ReviewUnavailable('ROS service unavailable')
        future = client.call_async(request)
        complete = Event()
        future.add_done_callback(lambda _: complete.set())
        if not complete.wait(1.5):
            client.remove_pending_request(future)
            future.cancel()
            raise ReviewUnavailable('ROS service response timed out')
        return future.result()

    def _confirmation(self, message):
        return {
            'confirmation_id': message.confirmation_id,
            'command': self._convert(message.command),
            'state': message.state,
            'reason': message.reason,
            'expires_at_ms': message.expires_at_ns // 1_000_000,
        }

    def _on_status(self, message):
        if message.state != message.PENDING:
            with self._events_lock:
                self._events.appendleft(self._confirmation(message))

    def pending(self):
        response = self._call(self._pending, self._pending.srv_type.Request())
        return [self._confirmation(item) for item in response.requests]

    def history(self):
        response = self._call(self._memory, self._memory.srv_type.Request(limit=20))
        if not response.success:
            raise ReviewUnavailable('Task memory could not read its records')
        return [{
            'command': self._convert(item.command),
            'state': item.state,
            'reason': item.reason,
            'updated_at_ms': item.updated_at_ns // 1_000_000,
        } for item in response.tasks]

    def decisions(self):
        with self._events_lock:
            return list(self._events)

    def decide(self, confirmation_id, choice):
        reply = self._call(
            self._decision,
            self._decision.srv_type.Request(confirmation_id=confirmation_id, decision=choice),
        )
        return {'accepted': reply.accepted, 'reason': reply.reason}

    def close(self):
        self._executor.shutdown()
        self._thread.join()
        self._node.destroy_node()
        self._context.try_shutdown()


_client_lock = Lock()
_client = None


def review_client():
    global _client
    with _client_lock:
        if _client is None:
            try:
                _client = SkillReviewClient()
            except ImportError:
                raise ReviewUnavailable(
                    'Source the ROS workspace with humanoid_skill_interfaces',
                ) from None
        return _client


def close_skill_review():
    global _client
    with _client_lock:
        if _client is not None:
            _client.close()
            _client = None


def _loopback(host):
    if host == 'localhost':
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def _local_operator(request):
    return (
        request.client is not None and _loopback(request.client.host)
        and _loopback(request.url.hostname)
    )


def _read_section(read):
    try:
        return {'available': True, 'items': read(), 'error': ''}
    except ReviewUnavailable as error:
        return {'available': False, 'items': [], 'error': str(error)}


def skill_review_state(request: Request):
    try:
        client = review_client()
        pending = _read_section(client.pending)
        history = _read_section(client.history)
        decisions = client.decisions()
    except ReviewUnavailable as error:
        pending = history = {'available': False, 'items': [], 'error': str(error)}
        decisions = []
    return {
        'pending': pending,
        'history': history,
        'decisions': decisions,
        'operator_controls': _local_operator(request),
        'server_time_ms': time.time_ns() // 1_000_000,
    }


def decide_skill_review(
    request: Request,
    body: OperatorDecision,
    confirmation_id: str = Path(pattern=r'^[0-9a-f]{32}$'),
):
    origin = f'{request.url.scheme}://{request.url.netloc}'
    if not _local_operator(request) or request.headers.get('origin') != origin:
        raise HTTPException(403, 'Use the local dashboard to review a skill')
    try:
        return review_client().decide(confirmation_id, body.decision)
    except ReviewUnavailable as error:
        raise HTTPException(503, str(error)) from None
