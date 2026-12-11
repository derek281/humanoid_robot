"""Publish structured skill intents from final English and Korean transcripts."""

from collections import deque
import json
import re
import unicodedata

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


# Each phrasing must match the entire utterance. The target slot is checked separately.
RULES = {
    'en': (
        ('stop_motion', None, r'stop(?: moving)?'),
        ('look_at_object', 'object', r'look at (?P<target>.+)'),
        ('grasp_object', 'object', r'(?:pick up|grasp) (?P<target>.+)'),
        ('handover', 'object', r'(?:hand|give) me (?P<target>.+)'),
        ('walk_to', 'destination', r'(?:walk|go) to (?P<target>.+)'),
    ),
    'ko': (
        ('stop_motion', None, r'정지(?:해(?: ?주세요)?|하세요)?|멈춰(?:요| ?주세요)?|멈추세요'),
        ('look_at_object', 'object', r'(?P<target>.+?)[을를] (?:봐(?:요| ?주세요)?|보세요)'),
        ('grasp_object', 'object', r'(?P<target>.+?)[을를] (?:집어(?:요| ?주세요)?|잡아(?:요| ?주세요)?)'),
        ('handover', 'object', r'(?P<target>.+?)[을를] 건네(?: ?주세요| ?줘(?:요)?)'),
        ('walk_to', 'destination', r'(?P<target>.+?)(?:으로|로|에|까지) (?:가(?:요|세요| ?주세요)?)'),
    ),
}
TARGET = {
    'en': re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*(?: [a-z0-9]+(?:[-'][a-z0-9]+)*){0,4}"),
    'ko': re.compile(r'[가-힣a-z0-9]+(?:[ -][가-힣a-z0-9]+){0,4}'),
}
COMPOUND_TARGET = {
    'en': re.compile(r"\b(?:and|then|or|but|if|while|unless|not|never|don't|please)\b"
                     r"|\b(?:stop moving|look at|pick up|walk to|go to|hand me|give me)\b"),
    'ko': re.compile(r'그리고|그다음|또는|아니면|하지 마|말고|다음에|주세요|가세요|멈춰'
                     r'|(?:^| )(?:보고|집고|잡고|건네고|가고|멈추고|정지하고)(?: |$)'),
}


def parse_intent(text, language):
    """Return an intent and its arguments for a supported complete phrase."""
    phrase = ' '.join(unicodedata.normalize('NFKC', text).casefold().split())
    phrase = phrase.rstrip('.!').rstrip()
    if language == 'en':
        phrase = re.sub(r'^please,? |,? please$', '', phrase)

    for intent, argument, pattern in RULES.get(language, ()):
        match = re.fullmatch(pattern, phrase)
        if not match:
            continue
        if argument is None:
            return intent, {}
        target = match['target'].strip()
        if language == 'en':
            target = re.sub(r'^(?:the|a|an)(?: |$)', '', target)
        if TARGET[language].fullmatch(target) and not COMPOUND_TARGET[language].search(target):
            return intent, {argument: target}
    return None


def transcript_error(payload):
    """Validate the R08-01 final transcript envelope before parsing."""
    if (
        not isinstance(payload, dict)
        or type(payload.get('schema')) is not int or payload['schema'] != 2
    ):
        return 'invalid_schema'
    if payload.get('is_final') is not True or payload.get('result_type') != 'final':
        return 'not_final'
    if type(payload.get('duplicate')) is not bool:
        return 'invalid_transcript'
    if payload['duplicate']:
        return 'duplicate'
    if not isinstance(payload.get('language'), str) or payload['language'] not in RULES:
        return 'unsupported_language'
    if not isinstance(payload.get('text'), str) or not 0 < len(payload['text'].strip()) <= 512:
        return 'invalid_transcript'
    if (
        type(payload.get('utterance_id')) is not int or payload['utterance_id'] <= 0
        or not isinstance(payload.get('source_frame_id'), str)
        or type(payload.get('start_stamp_ns')) is not int
        or type(payload.get('end_stamp_ns')) is not int
        or not 0 <= payload['start_stamp_ns'] < payload['end_stamp_ns']
    ):
        return 'invalid_transcript'
    return None


class VoiceCommandNode(Node):
    """Translate the STT final stream into intents for downstream consumers."""

    def __init__(self):
        """Create the transcript input, intent output, and parser status topics."""
        super().__init__('voice_command_node')
        input_topic, intent_topic, status_topic = '/stt/final', '/voice/intent', '/voice/status'
        topics = {
            self.resolve_topic_name(name) for name in (input_topic, intent_topic, status_topic)
        }
        if len(topics) != 3:
            raise ValueError('Voice command input, intent, and status topics must be distinct')
        self.intent_publisher = self.create_publisher(String, intent_topic, 10)
        self.status_publisher = self.create_publisher(String, status_topic, 10)
        self.create_subscription(String, input_topic, self.on_transcript, 10)
        self.recent = deque(maxlen=128)

    def on_transcript(self, message):
        """Parse one message and report whether it yielded a supported intent."""
        try:
            payload = json.loads(message.data)
        except (ValueError, RecursionError):
            self.report('invalid_json')
            return
        utterance_id = payload.get('utterance_id') if isinstance(payload, dict) else None
        utterance_id = utterance_id if type(utterance_id) is int else None
        error = transcript_error(payload)
        if error:
            self.report(error, utterance_id)
            return

        source = {
            key: payload[key] for key in (
                'utterance_id', 'source_frame_id', 'start_stamp_ns', 'end_stamp_ns', 'language',
            )
        }
        identity = tuple(source.values())
        if identity in self.recent:
            self.report('duplicate', utterance_id)
            return
        self.recent.append(identity)

        parsed = parse_intent(payload['text'], payload['language'])
        if parsed is None:
            self.report('unsupported_phrase', utterance_id)
            return
        intent, arguments = parsed
        result = {'schema': 1, 'intent': intent, 'arguments': arguments,
                  'text': payload['text'], **source}
        self.intent_publisher.publish(String(data=json.dumps(result, ensure_ascii=False)))
        self.report('parsed', utterance_id)

    def report(self, reason, utterance_id=None):
        """Publish a status event for the current transcript."""
        self.status_publisher.publish(String(data=json.dumps({
            'schema': 1, 'state': 'parsed' if reason == 'parsed' else 'ignored',
            'reason': reason, 'utterance_id': utterance_id,
        })))


def main(args=None):
    """Run the transcript parser."""
    rclpy.init(args=args)
    node = VoiceCommandNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
