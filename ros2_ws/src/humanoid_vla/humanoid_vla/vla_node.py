"""Ground object skill proposals in timestamp-matched camera crops."""

import base64
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import math
import re
import time

import cv2
from humanoid_llm_bridge.llm_bridge_node import bounded_string, complete
from humanoid_scene_prompt.scene_prompt_builder_node import index, number, stamp
from humanoid_voice_command.voice_command_node import parse_intent
import numpy as np
from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import String


OBJECT_SKILLS = frozenset(('look_at_object', 'grasp_object', 'handover'))
FRAME_CACHE_SIZE = 32
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_CANDIDATES = 4
MATCH_FORMAT = {
    'type': 'json_object',
    'schema': {
        'type': 'object',
        'properties': {'match': {'enum': ['yes', 'no', 'unsure']}},
        'required': ['match'],
        'additionalProperties': False,
    },
}


@dataclass(frozen=True)
class Candidate:
    """One detection tied to a specific scene image."""

    detection_index: int
    class_name: str
    box: tuple


def frame_key(frame_id, acquisition):
    """Return the camera frame and acquisition timestamp used to match inputs."""
    acquisition = stamp(acquisition)
    if bounded_string(frame_id, 128) and acquisition is not None:
        return frame_id, acquisition['sec'], acquisition['nanosec']
    raise ValueError('Expected a camera frame ID and acquisition timestamp')


def read_scene(scene):
    """Read scene metadata and image-space detections from R06-07."""
    if (not isinstance(scene, dict) or type(scene.get('schema_version')) is not int
            or scene['schema_version'] != 1 or not isinstance(scene.get('objects'), list)):
        raise ValueError('Expected a schema-1 scene with detections')
    key = frame_key(scene.get('frame_id'), scene.get('stamp'))
    size = scene.get('image_width'), scene.get('image_height')
    if not all(type(dimension) is int and dimension > 0 for dimension in size):
        raise ValueError('Expected positive pixel dimensions')
    candidates = {}
    for item in scene['objects']:
        if not isinstance(item, dict) or not isinstance(item.get('bbox_xyxy'), dict):
            continue
        detection_id = index(item.get('detection_index'))
        label = item.get('class_name')
        box = tuple(number(item['bbox_xyxy'].get(axis)) for axis in ('x1', 'y1', 'x2', 'y2'))
        if (detection_id is not None and bounded_string(label, 128) and None not in box
                and box[0] < box[2] and box[1] < box[3]):
            candidates[detection_id] = Candidate(detection_id, label, box)
    return key, size, tuple(candidates.values())


def relevant_candidates(candidates, target):
    """Prefer detector classes explicitly named in the language target."""
    matching = [
        entry for entry in candidates
        if re.search(r'(?<!\w)' + re.escape(entry.class_name.casefold()) + r'(?!\w)',
                     target.casefold())
    ]
    return matching or candidates


def candidate_image(image, candidate):
    """Encode one bounding-box crop as a bounded JPEG data URL."""
    pixels = np.frombuffer(image.data, dtype=np.uint8).reshape(image.height, image.step)
    pixels = pixels[:, :image.width * 3].reshape(image.height, image.width, 3)
    x1, y1, x2, y2 = candidate.box
    crop = pixels[max(0, math.floor(y1)):min(image.height, max(0, math.ceil(y2))),
                  max(0, math.floor(x1)):min(image.width, max(0, math.ceil(x2)))]
    if not crop.size:
        raise ValueError('Detection lies outside the camera frame')
    if image.encoding == 'rgb8':
        crop = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
    if max(crop.shape[:2]) > 384:
        scale = 384 / max(crop.shape[:2])
        size = tuple(max(1, round(dimension * scale)) for dimension in crop.shape[:2][::-1])
        crop = cv2.resize(crop, size, interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode('.jpg', crop, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise ValueError('Could not encode candidate JPEG')
    return 'data:image/jpeg;base64,' + base64.b64encode(data).decode('ascii')


def match_messages(data_url, candidate, target):
    """Ask the model to check the visual properties of one region."""
    question = (
        f'Does this photo crop show the requested object "{target}"? '
        f'The detector category is "{candidate.class_name}". '
        'Check the requested visual attributes against the pixels. '
        'Answer yes if they match, no if they clearly differ, and unsure if ambiguous. '
        'Return a JSON object with the single key match.'
    )
    return [{'role': 'user', 'content': [
        {'type': 'image_url', 'image_url': {'url': data_url}},
        {'type': 'text', 'text': question},
    ]}]


def model_match(port, timeout, model, image, candidate, target):
    """Return one match decision or a failure reason."""
    try:
        messages = match_messages(candidate_image(image, candidate), candidate, target)
    except (ValueError, cv2.error):
        return None, 'invalid_candidate_image'
    response = complete(
        port, timeout, model, 48, messages, response_format=MATCH_FORMAT, cache_prompt=False,
    )
    if response['status'] != 'ok':
        return None, response['error']
    if response['finish_reason'] == 'stop':
        try:
            answer = json.loads(response['text'])
        except (ValueError, RecursionError):
            answer = None
        if isinstance(answer, dict) and answer.keys() == {'match'}:
            if answer['match'] in ('yes', 'no', 'unsure'):
                return answer['match'], None
    return None, 'invalid_model_decision'


def ground_target(image, candidates, target, judge):
    """Propose a target only when one candidate matches and the rest are ruled out."""
    matches = []
    uncertain = False
    for candidate in candidates:
        decision, error = judge(image, candidate, target)
        if error:
            return None, error
        if decision == 'yes':
            matches.append(candidate)
            if len(matches) > 1:
                return None, 'ambiguous_target'
        uncertain = uncertain or decision == 'unsure'
    if uncertain:
        return None, 'uncertain_target'
    if not matches:
        return None, 'no_target'
    return matches[0], None


class VlaNode(Node):
    """Join camera frames and scenes, then publish grounded skill candidates."""

    def __init__(self):
        """Set up the model worker and ROS inputs and outputs."""
        super().__init__('vla_node')
        read_only = ParameterDescriptor(read_only=True)
        self.port = self.declare_parameter('server_port', 8081, read_only).value
        self.model = self.declare_parameter('model', 'vision-model', read_only).value
        self.timeout = self.declare_parameter('timeout_sec', 15.0, read_only).value
        self.frame_age = self.declare_parameter('frame_max_age_sec', 1.5, read_only).value
        if (not 0 < self.port <= 65_535 or not bounded_string(self.model, 256)
                or not all(math.isfinite(value) and value > 0
                           for value in (self.timeout, self.frame_age))):
            raise ValueError('Expected a valid server port, model and positive timeouts')

        self.frames = deque(maxlen=FRAME_CACHE_SIZE)
        self.scenes = deque(maxlen=FRAME_CACHE_SIZE)
        self.recent = deque(maxlen=128)
        self.pending = None
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.proposals = self.create_publisher(String, '/ai/vla/proposal', 10)
        self.create_subscription(Image, '/camera/color/image_raw', self.on_image,
                                 qos_profile_sensor_data)
        self.create_subscription(String, '/perception/scene_state', self.on_scene, 5)
        self.create_subscription(String, '/ai/vla/request', self.on_request, 10)
        self.create_subscription(String, '/voice/intent', self.on_voice, 10)
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(0.05, self.publish_finished, clock=steady)

    def on_image(self, image):
        """Cache a valid RGB or BGR frame awaiting its semantic scene."""
        if (image.encoding not in ('rgb8', 'bgr8') or not (image.width and image.height)
                or image.step < image.width * 3
                or len(image.data) != image.height * image.step
                or len(image.data) > MAX_IMAGE_BYTES):
            return
        try:
            key = frame_key(image.header.frame_id, {
                'sec': image.header.stamp.sec, 'nanosec': image.header.stamp.nanosec,
            })
        except ValueError:
            return
        self.frames.append((key, time.monotonic(), image))

    def on_scene(self, message):
        """Store recent detection lists for an exact frame and time join."""
        try:
            key, size, candidates = read_scene(json.loads(message.data))
        except (ValueError, RecursionError) as error:
            self.get_logger().warning(f'Ignored VLA scene: {error}', throttle_duration_sec=5.0)
            return
        self.scenes.append((key, (size, candidates)))

    def latest_pair(self):
        """Choose the most recently received fresh frame with a matching scene."""
        scenes = dict(self.scenes)
        oldest = time.monotonic() - self.frame_age
        for key, received_at, image in reversed(self.frames):
            if received_at < oldest:
                break
            size, candidates = scenes.get(key, (None, None))
            if size == (image.width, image.height):
                return key, image, candidates
        return None

    def read_message(self, message):
        """Read the common ROS JSON envelope."""
        try:
            payload = json.loads(message.data) if len(message.data) <= 32_768 else None
            if isinstance(payload, dict) and type(payload.get('schema')) is int:
                if payload['schema'] == 1:
                    return payload
        except (ValueError, RecursionError):
            pass
        return {}

    def on_request(self, message):
        """Parse an explicit VLA language request."""
        payload = self.read_message(message)
        request_id, text = payload.get('request_id'), payload.get('text')
        language = payload.get('language', 'en')
        if not bounded_string(request_id, 128):
            return
        parsed = None
        if bounded_string(text, 512) and language in ('en', 'ko'):
            parsed = parse_intent(text, language)
        self.submit(request_id, parsed, 'request')

    def on_voice(self, message):
        """Accept object intents from the R08-02 voice parser."""
        payload = self.read_message(message)
        intent, arguments = payload.get('intent'), payload.get('arguments')
        if not isinstance(intent, str) or intent not in OBJECT_SKILLS:
            return
        utterance, start = payload.get('utterance_id'), payload.get('start_stamp_ns')
        source = payload.get('source_frame_id')
        if (index(utterance) in (None, 0) or type(start) is not int or not 0 <= start < 2**64
                or not bounded_string(source, 64) or not isinstance(arguments, dict)
                or not bounded_string(arguments.get('object'), 128)):
            return
        request_id = f'voice:{source}:{utterance}:{start}'
        self.submit(request_id, (intent, {'object': arguments['object']}), 'voice')

    def submit(self, request_id, parsed, source):
        """Admit one request and prepare the matched frame for the worker."""
        if request_id in self.recent:
            return
        self.recent.append(request_id)
        metadata = {'schema': 1, 'request_id': request_id, 'source': source}
        if parsed is None or parsed[0] not in OBJECT_SKILLS:
            self.publish(metadata, None, 'unsupported_intent')
            return
        self.publish_finished()
        if self.pending is not None:
            self.publish(metadata, None, 'busy')
            return
        pair = self.latest_pair()
        if pair is None:
            self.publish(metadata, None, 'frame_unavailable')
            return
        (frame_id, sec, nanosec), image, candidates = pair
        intent, arguments = parsed
        target = arguments['object']
        metadata.update(intent=intent, arguments=arguments, frame_id=frame_id,
                        stamp={'sec': sec, 'nanosec': nanosec})
        candidates = relevant_candidates(candidates, target)
        if not candidates or len(candidates) > MAX_CANDIDATES:
            reason = 'no_target' if not candidates else 'too_many_candidates'
            self.publish(metadata, None, reason)
            return
        future = self.worker.submit(ground_target, image, candidates, target, self.judge)
        self.pending = metadata, future

    def judge(self, image, candidate, target):
        """Evaluate one candidate using the configured vision-language model."""
        return model_match(self.port, self.timeout, self.model, image, candidate, target)

    def publish_finished(self):
        """Publish a worker result from the ROS executor thread."""
        if self.pending is not None:
            metadata, future = self.pending
            if future.done():
                self.pending = None
                self.publish(metadata, *future.result())

    def publish(self, metadata, candidate, reason):
        """Publish one correlated proposal or a reason to abstain."""
        if candidate is not None:
            result = {'status': 'proposed', 'target': {
                'detection_index': candidate.detection_index, 'class_name': candidate.class_name,
            }}
        else:
            result = {'status': 'rejected', 'reason': reason}
        self.proposals.publish(String(data=json.dumps({**metadata, **result})))


def main(args=None):
    """Run the VLA node and wait for the active worker at shutdown."""
    rclpy.init(args=args)
    node = VlaNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.worker.shutdown(wait=True)
        node.destroy_node()
        rclpy.try_shutdown()
