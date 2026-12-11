"""Validate skill proposals and publish typed command candidates."""

from collections import OrderedDict, deque
import json
import math
import time

from humanoid_scene_prompt.scene_prompt_builder_node import stamp
from humanoid_skill_interfaces.msg import SkillCommand
from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


OBJECT_SKILLS = frozenset(('look_at_object', 'grasp_object', 'handover'))
MAX_SCENES = 4096


def valid_name(value, limit=128):
    """Accept a bounded printable identifier or name."""
    return isinstance(value, str) and 0 < len(value) <= limit and value.isprintable() and bool(
        value.strip(),
    )


def uint(value, bits):
    """Check an integer before assigning it to a ROS or provenance field."""
    return type(value) is int and 0 <= value < 2**bits


def schema_one(payload, field='schema'):
    """Recognize a version-1 envelope without accepting Boolean or float versions."""
    return isinstance(payload, dict) and type(payload.get(field)) is int and payload[field] == 1


def scene_key(frame_id, timestamp):
    """Build a key for a single camera frame acquisition."""
    timestamp = stamp(timestamp)
    if not valid_name(frame_id) or timestamp is None:
        raise ValueError('invalid_scene_reference')
    return frame_id, timestamp['sec'], timestamp['nanosec']


def scene_detections(payload):
    """Extract identities from an R06-07 scene for later exact lookup."""
    if not schema_one(payload, 'schema_version') or not isinstance(payload.get('objects'), list):
        raise ValueError('invalid_scene')
    key = scene_key(payload.get('frame_id'), payload.get('stamp'))
    detections = {}
    for row in payload['objects']:
        if not isinstance(row, dict):
            continue
        index, label = row.get('detection_index'), row.get('class_name')
        if uint(index, 32) and valid_name(label):
            if index in detections:
                raise ValueError('duplicate_detection_index')
            detections[index] = label
    return key, detections


class SceneHistory:
    """Keep a bounded history long enough for delayed model results."""

    def __init__(self, age):
        """Set the retention window in seconds."""
        self.age = age
        self.entries = OrderedDict()

    def add(self, key, detections, now):
        """Store an acquisition once within the retention window."""
        while self.entries and next(iter(self.entries.values()))[0] < now - self.age:
            self.entries.popitem(last=False)
        if key not in self.entries:
            self.entries[key] = now, detections
            if len(self.entries) > MAX_SCENES:
                self.entries.popitem(last=False)

    def verify(self, key, index, label, now):
        """Require the exact recorded index and class from the cited frame."""
        seen, detections = self.entries.get(key, (None, {}))
        if seen is None or seen < now - self.age:
            raise ValueError('scene_reference_unavailable')
        if detections.get(index) != label:
            raise ValueError('detection_mismatch')


def voice_request_id(payload):
    """Correlate a deterministic voice intent with its STT source and utterance."""
    utterance = payload.get('utterance_id')
    start, end = payload.get('start_stamp_ns'), payload.get('end_stamp_ns')
    source = payload.get('source_frame_id')
    if (not valid_name(source, 64) or not uint(utterance, 64) or utterance == 0
            or not uint(start, 64) or not uint(end, 64) or start >= end
            or payload.get('language') not in ('en', 'ko')):
        raise ValueError('invalid_voice_provenance')
    return f'voice:{source}:{utterance}:{start}'


def motion_command(request_id, source, skill, arguments):
    """Make a typed command for an exact stop or a named destination."""
    if skill == 'stop_motion':
        if arguments != {}:
            raise ValueError('invalid_arguments')
        return SkillCommand(request_id=request_id, source=source, skill=skill)
    if skill == 'walk_to':
        if (not isinstance(arguments, dict) or arguments.keys() != {'destination'}
                or not valid_name(arguments['destination'], 256)):
            raise ValueError('invalid_arguments')
        return SkillCommand(request_id=request_id, source=source, skill=skill,
                            destination=arguments['destination'].strip(),
                            requires_confirmation=True)
    raise ValueError('unsupported_skill')


def decode_llm(request_id, payload):
    """Decode only completed structured results from an opted-in model request."""
    if payload.get('mode') != 'skill_command':
        raise ValueError('invalid_model_mode')
    if payload.get('status') != 'ok':
        raise ValueError('upstream_rejected')
    if payload.get('finish_reason') != 'stop':
        raise ValueError('incomplete_model_response')
    text = payload.get('text')
    if not isinstance(text, str) or len(text) > 4_096:
        raise ValueError('invalid_model_output')
    try:
        answer = json.loads(text)
    except (ValueError, RecursionError):
        raise ValueError('invalid_model_output') from None
    if not isinstance(answer, dict) or answer.keys() != {'skill', 'destination'}:
        raise ValueError('invalid_model_output')
    skill, destination = answer['skill'], answer['destination']
    if skill == 'none' and destination == '':
        raise ValueError('no_skill')
    arguments = (
        {} if skill == 'stop_motion' and destination == '' else {'destination': destination}
    )
    return motion_command(request_id, 'llm', skill, arguments)


def decode_vla(request_id, payload, history, now):
    """Create an object skill only when its detection reference is verified."""
    if payload.get('status') != 'proposed':
        raise ValueError('upstream_rejected')
    skill, arguments = payload.get('intent'), payload.get('arguments')
    target = payload.get('target')
    if not isinstance(skill, str) or skill not in OBJECT_SKILLS:
        raise ValueError('unsupported_skill')
    if (not isinstance(arguments, dict) or arguments.keys() != {'object'}
            or not valid_name(arguments['object'], 512)):
        raise ValueError('invalid_arguments')
    if not isinstance(target, dict):
        raise ValueError('invalid_detection')
    detection_index, label = target.get('detection_index'), target.get('class_name')
    if not uint(detection_index, 32) or not valid_name(label):
        raise ValueError('invalid_detection')
    key = scene_key(payload.get('frame_id'), payload.get('stamp'))
    history.verify(key, detection_index, label, now)
    frame_id, sec, nanosec = key
    command = SkillCommand(
        request_id=request_id, source='vla', skill=skill,
        requires_confirmation=skill != 'look_at_object',
        object_name=arguments['object'].strip(), has_detection=True,
        detection_index=detection_index, detection_class=label,
    )
    command.detection_header.frame_id = frame_id
    command.detection_header.stamp.sec = sec
    command.detection_header.stamp.nanosec = nanosec
    return command


class SkillCommandDecoderNode(Node):
    """Translate trusted input contracts into a consumer-facing skill interface."""

    def __init__(self):
        """Create the decoder topics and bounded scene history."""
        super().__init__('skill_command_decoder_node')
        age = self.declare_parameter(
            'scene_history_sec', 75.0, ParameterDescriptor(read_only=True),
        ).value
        if not math.isfinite(age) or age <= 0:
            raise ValueError('Expected a positive finite scene history duration')
        self.history = SceneHistory(age)
        self.recent = deque(maxlen=256)
        self.commands = self.create_publisher(SkillCommand, '/skills/command_candidate', 10)
        self.status = self.create_publisher(String, '/ai/skill_decoder/status', 10)
        self.create_subscription(String, '/perception/scene_state', self.on_scene, 10)
        for source, topic in (
            ('vla', '/ai/vla/proposal'), ('voice', '/voice/intent'), ('llm', '/ai/llm/response'),
        ):
            self.create_subscription(
                String, topic, lambda msg, key=source: self.on_input(key, msg), 10,
            )

    def on_scene(self, message):
        """Store index and class metadata for each valid semantic acquisition."""
        try:
            if len(message.data) > 2_000_000:
                raise ValueError('scene_too_large')
            key, detections = scene_detections(json.loads(message.data))
            self.history.add(key, detections, time.monotonic())
        except (ValueError, RecursionError) as error:
            self.get_logger().warning(f'Ignored decoder scene: {error}', throttle_duration_sec=5.0)

    def on_input(self, source, message):
        """Validate and deduplicate an upstream proposal before publishing a command."""
        request_id = None
        try:
            if len(message.data) > 65_536:
                raise ValueError('input_too_large')
            payload = json.loads(message.data)
            if not isinstance(payload, dict):
                raise ValueError('invalid_envelope')
            if source == 'llm' and payload.get('mode') != 'skill_command':
                return
            if source == 'voice':
                intent = payload.get('intent')
                if isinstance(intent, str) and intent in OBJECT_SKILLS:
                    return
                request_id = voice_request_id(payload)
            else:
                request_id = payload.get('request_id')
                if not valid_name(request_id):
                    request_id = None
                    raise ValueError('invalid_request_id')
            if not schema_one(payload):
                raise ValueError('invalid_schema')
            identity = source, request_id
            if identity in self.recent:
                self.report(source, request_id, 'ignored', 'duplicate')
                return
            self.recent.append(identity)

            if source == 'vla':
                command = decode_vla(request_id, payload, self.history, time.monotonic())
            elif source == 'llm':
                command = decode_llm(request_id, payload)
            else:
                command = motion_command(request_id, source, intent, payload.get('arguments'))
        except (json.JSONDecodeError, RecursionError):
            self.report(source, request_id, 'rejected', 'invalid_json')
            return
        except ValueError as error:
            self.report(source, request_id, 'rejected', str(error))
            return
        self.commands.publish(command)
        self.report(source, request_id, 'decoded', 'decoded')

    def report(self, source, request_id, state, reason):
        """Publish a diagnostics event for the input without a motion side effect."""
        self.status.publish(String(data=json.dumps({
            'schema': 1, 'source': source, 'request_id': request_id,
            'state': state, 'reason': reason,
        })))


def main(args=None):
    """Run the skill command decoder."""
    rclpy.init(args=args)
    node = SkillCommandDecoderNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
