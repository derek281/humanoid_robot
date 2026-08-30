# Layer 02-07 — Speaker Driver

## Purpose

Layer 02-07 provides the ROS 2 speaker-output subsystem for the
humanoid robot.

It accepts canonical PCM AudioFrame messages, validates and queues
them, applies gain/mute processing, and sends the processed audio to
either a deterministic virtual backend or a Linux ALSA physical
backend.

---

## ROS 2 Audio Input

Topic:

    /speaker/audio/playback

Type:

    humanoid_audio_msgs/msg/AudioFrame

QoS:

    RELIABLE
    VOLATILE
    KeepLast(5)

Canonical format:

    sample_rate: 16000 Hz
    channels: 1
    samples_per_channel: 320
    encoding: S16_LE

Frame duration:

    20 ms

Nominal publication rate:

    50 Hz

Payload:

    320 samples * 2 bytes = 640 bytes/frame

Maximum accepted frame age:

    200 ms

Future timestamp tolerance:

    200 ms

---

## Speaker State

Topic:

    /speaker/state

Type:

    humanoid_audio_msgs/msg/SpeakerState

Nominal publication rate:

    10 Hz

The state reports:

- device connectivity
- playback activity
- mute
- gain
- queue depth
- frames received
- frames played
- dropped frames
- stale frames
- underruns
- reconnect count
- PCM contract
- active backend
- active device
- backend status

---

## Services

Status:

    /speaker/get_status
    humanoid_audio_msgs/srv/SpeakerStatus

Gain:

    /speaker/set_gain
    humanoid_audio_msgs/srv/SetSpeakerGain

Mute:

    /speaker/set_mute
    humanoid_audio_msgs/srv/SetSpeakerMute

Stop:

    /speaker/stop
    std_srvs/srv/Trigger

---

## Queue Policy

Application queue:

    max 10 frames

Overflow policy:

    DROP_OLDEST

---

## Audio Processing

Gain range:

    0.0 .. 1.0

Default gain:

    0.70

Mute processing produces zero-valued PCM samples.

The stop-epoch mechanism prevents a frame dequeued before
/speaker/stop from reaching the backend after the stop operation.

---

## Backends

### VirtualSpeakerBackend

Backend name:

    virtual

Device:

    virtual:speaker0

Used for deterministic software validation.

The backend validates canonical PCM, simulates real-time playback,
and provides deterministic PCM analysis.

### AlsaSpeakerBackend

Backend name:

    alsa

Physical device is configured by:

    config/speaker_physical.yaml

The physical configuration file is the source of truth for the
selected ALSA device.

Supported PCM:

    S16_LE
    interleaved
    16000 Hz
    mono

ALSA operations include:

- snd_pcm_open
- snd_pcm_set_params
- snd_pcm_prepare
- snd_pcm_writei
- snd_pcm_recover
- snd_pcm_drop
- snd_pcm_close

Underrun:

    -EPIPE
    -> recover/prepare
    -> increment underrun_count

Disconnect:

    -> device_connected=false
    -> status=ALSA_DISCONNECTED_RETRYING

Reconnect:

    retry period = reconnect_period_ms
    default = 1000 ms

Successful reconnect:

    device_connected=true
    status=ALSA_BACKEND_READY
    reconnect_count++

---

## Diagnostics

Supervisor node:

    /speaker_supervisor

Diagnostics topic:

    /diagnostics

Nominal diagnostic rate:

    2 Hz

Required diagnostic names:

    layer02-07/speaker/summary
    layer02-07/speaker/input
    layer02-07/speaker/device
    layer02-07/speaker/playback
    layer02-07/speaker/buffer

Idle playback is not considered a fault.

No /speaker/audio/playback publisher is WARN rather than ERROR.

---

## Virtual Fixture

Node:

    /speaker_virtual_fixture

Signal:

    440 Hz sine

Format:

    16000 Hz
    mono
    320 samples/frame
    S16_LE
    50 frames/sec

---

## Automated Acceptance

Acceptance node:

    /speaker_acceptance

Virtual acceptance requires all five diagnostics to remain OK for
five consecutive diagnostic arrays.

Physical final acceptance also requires all five diagnostics to
remain OK for five consecutive diagnostic arrays while using the
ALSA backend.

---

## Layer Validation Sections

    02-07.01  Canonical interface / acceptance contract
    02-07.02  speaker_output core
    02-07.03  PCM validation / timestamps / bounded queue
    02-07.04  Gain / mute / worker / stop epoch
    02-07.05  SpeakerBackend abstraction
    02-07.06  VirtualSpeakerBackend
    02-07.07  Supervisor / diagnostics
    02-07.08  Virtual fixture / automated acceptance
    02-07.09  Fault injection / recovery
    02-07.10  ALSA backend
    02-07.11  Physical speaker validation
    02-07.12  Final acceptance / documentation

---

## Production Hardware Path

    ROS AudioFrame
        |
        v
    speaker_output
        |
        v
    AlsaSpeakerBackend
        |
        v
    Linux ALSA device
        |
        v
    audio output / amplifier
        |
        v
    physical speaker

For a passive speaker, an appropriate audio power amplifier is
required between line-level audio output and the speaker.

---

## Final Status Rule

The layer may be marked fully PASS only after real ALSA hardware and
physical audible speaker validation have passed.

If only software/virtual validation has been completed, use:

    SOFTWARE / VIRTUAL VALIDATED
    PHYSICAL PENDING
