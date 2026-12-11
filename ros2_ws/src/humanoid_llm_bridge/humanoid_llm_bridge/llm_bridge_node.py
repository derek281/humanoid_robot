"""Send explicit ROS requests to a local chat-completions server."""

from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
import json
import math
import time

from humanoid_scene_prompt.scene_prompt_builder_node import stamp
from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from std_msgs.msg import String


MAX_SCENE_LENGTH = 65_536
MAX_RESPONSE_BYTES = 262_144
CHAT_PATH = '/v1/chat/completions'
SYSTEM_PROMPT = (
    'You answer questions for the ASIMOV robot. Answer in the language of the question. '
    'Report uncertainty when the available evidence is insufficient.'
)
SKILL_PROMPT = (
    'Translate only an explicit request to stop moving or walk to a named destination. '
    'Return JSON with skill and destination. Use stop_motion with an empty destination for '
    'a stop request. Use walk_to with the requested place as destination. Use none with an '
    'empty destination for questions, negation, ambiguous requests, and other actions.'
)
SKILL_RESPONSE_FORMAT = {
    'type': 'json_object',
    'schema': {
        'type': 'object',
        'properties': {
            'skill': {'enum': ['stop_motion', 'walk_to', 'none']},
            'destination': {'type': 'string'},
        },
        'required': ['skill', 'destination'],
        'additionalProperties': False,
    },
}


def bounded_string(value, limit):
    """Check for nonempty text within the given character limit."""
    return isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip())


def read_request(payload):
    """Read one schema-1 request, scene preference, and response mode."""
    if not isinstance(payload, dict) or type(payload.get('schema')) is not int:
        raise ValueError('Expected request schema 1')
    text = payload.get('text')
    use_scene = payload.get('use_scene', False)
    mode = payload.get('mode', 'text')
    if payload['schema'] != 1 or not bounded_string(text, 2_048) or type(use_scene) is not bool:
        raise ValueError('Expected schema 1, nonempty text, and a Boolean use_scene')
    if mode not in ('text', 'skill_command'):
        raise ValueError('Expected a supported response mode')
    return text.strip(), use_scene, mode


@dataclass(frozen=True)
class SceneContext:
    """Validated prompt messages and ROS metadata for one scene snapshot."""

    system: str
    snapshot: dict
    metadata: dict
    received_at: float


def read_scene(payload, received_at):
    """Read the R08-03 prompt envelope and verify the snapshot provenance."""
    if (not isinstance(payload, dict) or type(payload.get('schema')) is not int
            or payload['schema'] != 1):
        raise ValueError('Expected scene prompt schema 1')
    frame_id, acquisition = payload.get('frame_id'), stamp(payload.get('stamp'))
    messages = payload.get('messages')
    if (not bounded_string(frame_id, 128) or acquisition is None
            or not isinstance(messages, list) or len(messages) != 2):
        raise ValueError('Expected scene frame, acquisition time, and two messages')
    system, user = messages
    for message, role in ((system, 'system'), (user, 'user')):
        if (not isinstance(message, dict) or message.get('role') != role
                or not bounded_string(message.get('content'), MAX_SCENE_LENGTH)):
            raise ValueError(f'Invalid scene {role} message')

    snapshot = json.loads(user['content'])
    if (not isinstance(snapshot, dict) or snapshot.get('frame_id') != frame_id
            or stamp(snapshot.get('stamp')) != acquisition):
        raise ValueError('Scene snapshot provenance does not match its envelope')
    # Reject nonstandard JSON numeric values before caching the scene.
    json.dumps(snapshot, allow_nan=False)
    return SceneContext(system['content'], snapshot, {
        'frame_id': frame_id, 'stamp': acquisition,
    }, received_at)


def chat_messages(text, scene, mode='text'):
    """Build system and user messages with optional structured scene context."""
    system, user = (SKILL_PROMPT if mode == 'skill_command' else SYSTEM_PROMPT), text
    if scene is not None:
        system += ' Answer the question field using the scene field as context. ' + scene.system
        user = json.dumps({'question': text, 'scene': scene.snapshot}, separators=(',', ':'))
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def completion_response(body):
    """Read a text response from the backend's first completion choice."""
    try:
        choice = json.loads(body)['choices'][0]
        message, reason = choice['message'], choice['finish_reason']
        text = message['content']
        if (message['role'] == 'assistant' and bounded_string(text, MAX_RESPONSE_BYTES)
                and bounded_string(reason, 64)):
            return {'status': 'ok', 'text': text, 'finish_reason': reason}
    except (IndexError, KeyError, TypeError, ValueError, RecursionError):
        pass
    return {'status': 'error', 'error': 'invalid_backend_response'}


def complete(
    port, timeout, model, max_tokens, messages, *, response_format=None, cache_prompt=None,
):
    """Call the loopback server and return a terminal result for the ROS request."""
    payload = {
        'model': model, 'messages': messages, 'stream': False, 'max_tokens': max_tokens,
        'temperature': 0,
    }
    if response_format is not None:
        payload['response_format'] = response_format
    if cache_prompt is not None:
        payload['cache_prompt'] = cache_prompt
    body = json.dumps(payload)
    connection = HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        connection.request('POST', CHAT_PATH, body, {'Content-Type': 'application/json'})
        with connection.getresponse() as response:
            if response.status != 200:
                return {'status': 'error', 'error': 'backend_http_error',
                        'http_status': response.status}
            data = response.read(MAX_RESPONSE_BYTES + 1)
            if len(data) <= MAX_RESPONSE_BYTES and response.length in (None, 0):
                return completion_response(data)
            return {'status': 'error', 'error': 'invalid_backend_response'}
    except TimeoutError:
        return {'status': 'error', 'error': 'backend_timeout'}
    except HTTPException:
        return {'status': 'error', 'error': 'invalid_backend_response'}
    except (OSError, OverflowError):
        return {'status': 'error', 'error': 'backend_unavailable'}
    finally:
        connection.close()


class LlmBridgeNode(Node):
    """Cache scenes and run a single model request without blocking ROS callbacks."""

    def __init__(self):
        """Configure the local model transport and ROS interfaces."""
        super().__init__('llm_bridge_node')
        read_only = ParameterDescriptor(read_only=True)
        self.port = self.declare_parameter('server_port', 8080, read_only).value
        self.model = self.declare_parameter('model', 'local-model', read_only).value
        self.timeout = self.declare_parameter('timeout_sec', 15.0, read_only).value
        self.scene_max_age = self.declare_parameter('scene_max_age_sec', 2.0, read_only).value
        self.max_tokens = self.declare_parameter('max_tokens', 128, read_only).value
        if (not 0 < self.port <= 65_535 or not bounded_string(self.model, 256)
                or not 0 < self.max_tokens <= 2_048 or not all(
                    math.isfinite(value) and value > 0
                    for value in (self.timeout, self.scene_max_age)
                )):
            raise ValueError('Expected a valid server port, model, timeouts, and token limit')

        self.scene = None
        self.pending = None
        self.recent = deque(maxlen=128)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.responses = self.create_publisher(String, '/ai/llm/response', 10)
        self.create_subscription(String, '/ai/scene_prompt', self.on_scene, 1)
        self.create_subscription(String, '/ai/llm/request', self.on_request, 10)
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(0.05, self.publish_finished, clock=steady)

    def on_scene(self, message):
        """Refresh context when a valid scene prompt arrives."""
        try:
            if len(message.data) > MAX_SCENE_LENGTH:
                raise ValueError('Scene prompt exceeds the size limit')
            self.scene = read_scene(json.loads(message.data), time.monotonic())
        except (ValueError, RecursionError) as error:
            self.get_logger().warning(f'Ignored scene prompt: {error}', throttle_duration_sec=5.0)

    def on_request(self, message):
        """Check request correlation, workload, and scene age before model inference."""
        try:
            payload = json.loads(message.data) if len(message.data) <= 32_768 else None
        except (ValueError, RecursionError):
            payload = None
        request_id = payload.get('request_id') if isinstance(payload, dict) else None
        if not bounded_string(request_id, 128):
            self.get_logger().warning('LLM request needs a request_id', throttle_duration_sec=5.0)
            return
        if request_id in self.recent:
            return
        self.recent.append(request_id)

        try:
            text, use_scene, mode = read_request(payload)
        except ValueError:
            mode = 'skill_command' if payload.get('mode') == 'skill_command' else 'text'
            self.publish_error(request_id, 'invalid_request', mode)
            return
        if self.pending is not None:
            self.publish_finished()
        if self.pending is not None:
            self.publish_error(request_id, 'busy', mode)
            return
        scene = self.scene if use_scene else None
        if use_scene and (
            scene is None or time.monotonic() - scene.received_at > self.scene_max_age
        ):
            self.publish_error(request_id, 'scene_unavailable', mode)
            return

        future = self.worker.submit(
            complete, self.port, self.timeout, self.model, self.max_tokens,
            chat_messages(text, scene, mode),
            response_format=SKILL_RESPONSE_FORMAT if mode == 'skill_command' else None,
        )
        self.pending = request_id, scene.metadata if scene is not None else None, mode, future

    def publish_finished(self):
        """Publish a completed request from the ROS executor thread."""
        if self.pending is not None:
            request_id, metadata, mode, future = self.pending
            if future.done():
                self.pending = None
                self.publish_response(request_id, metadata, mode, future.result())

    def publish_error(self, request_id, error, mode='text'):
        """Publish a terminal request admission error."""
        self.publish_response(request_id, None, mode, {'status': 'error', 'error': error})

    def publish_response(self, request_id, metadata, mode, result):
        """Publish one correlated success or error envelope."""
        payload = {
            'schema': 1, 'request_id': request_id, 'model': self.model,
            'scene': metadata, **result,
        }
        if mode == 'skill_command':
            payload['mode'] = mode
        self.responses.publish(String(data=json.dumps(payload, separators=(',', ':'))))


def main(args=None):
    """Run the LLM bridge and join its request worker at shutdown."""
    rclpy.init(args=args)
    node = LlmBridgeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.worker.shutdown(wait=True)
        node.destroy_node()
        rclpy.try_shutdown()
