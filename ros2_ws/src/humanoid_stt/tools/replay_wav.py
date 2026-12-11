#!/usr/bin/env python3
"""Replay a PCM WAV file through the robot's ROS audio input."""

import argparse
import math
import time
import wave

from humanoid_audio_msgs.msg import AudioFrame
import rclpy
from rclpy.qos import qos_profile_sensor_data


SAMPLE_RATE = 16000
FRAME_SAMPLES = 320
FRAME_SEC = FRAME_SAMPLES / SAMPLE_RATE
FRAME_BYTES = 2 * FRAME_SAMPLES


def main():
    """Publish each 20 ms audio frame followed by silence for the endpoint detector."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', help='16 kHz mono PCM16 WAV file')
    parser.add_argument('--topic', default='/pc_microphone/audio/asr')
    parser.add_argument('--frame-id', default='stt_wav_replay')
    args = parser.parse_args()

    try:
        waveform = wave.open(args.wav, 'rb')
    except (OSError, EOFError, wave.Error) as error:
        parser.error(str(error))

    with waveform:
        if (
            (waveform.getframerate(), waveform.getnchannels(), waveform.getsampwidth())
            != (SAMPLE_RATE, 1, 2) or waveform.getnframes() == 0
        ):
            parser.error('expected a nonempty 16 kHz mono PCM16 WAV file')

        rclpy.init(args=[])
        node = rclpy.create_node('stt_wav_replay')
        try:
            publisher = node.create_publisher(AudioFrame, args.topic, qos_profile_sensor_data)
            deadline = time.monotonic() + 5.0
            while not publisher.get_subscription_count() and time.monotonic() < deadline:
                rclpy.spin_once(node, timeout_sec=0.1)
            if not publisher.get_subscription_count():
                parser.exit(1, f'No audio subscriber on {args.topic}\n')

            audio_frames = math.ceil(waveform.getnframes() / FRAME_SAMPLES)
            start_ns = node.get_clock().now().nanoseconds
            start = time.monotonic()
            for i in range(audio_frames + 30):
                payload = waveform.readframes(FRAME_SAMPLES).ljust(FRAME_BYTES, b'\0')
                message = AudioFrame(
                    sample_rate=SAMPLE_RATE, channels=1, samples_per_channel=FRAME_SAMPLES,
                    encoding='S16_LE', data=payload,
                )
                stamp_ns = start_ns + i * 20_000_000
                message.header.stamp.sec, message.header.stamp.nanosec = divmod(stamp_ns, 10**9)
                message.header.frame_id = args.frame_id
                publisher.publish(message)
                time.sleep(max(0.0, start + (i + 1) * FRAME_SEC - time.monotonic()))
        except KeyboardInterrupt:
            pass
        finally:
            node.destroy_node()
            rclpy.try_shutdown()


if __name__ == '__main__':
    main()
