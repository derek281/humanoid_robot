import threading
import time


try:
    import gpiod
except ImportError:
    gpiod = None


class PhysicalPwmBackend:
    """
    Physical Futaba PWM input backend.

    Captures rising/falling GPIO edge timestamps using libgpiod
    and converts the HIGH pulse width to microseconds.
    """

    def __init__(self, node):
        self._node = node

        if gpiod is None:
            raise RuntimeError(
                'Python libgpiod module is not installed. '
                'Install python3-gpiod on the NanoPC T6.'
            )

        self._chip_name = str(
            node.get_parameter(
                'physical.gpio_chip'
            ).value
        )

        self._line_offset = int(
            node.get_parameter(
                'physical.gpio_line_offset'
            ).value
        )

        self._signal_timeout_sec = float(
            node.get_parameter(
                'physical.signal_timeout_sec'
            ).value
        )

        if self._line_offset < 0:
            raise RuntimeError(
                'physical.gpio_line_offset has not been configured'
            )

        if self._signal_timeout_sec <= 0.0:
            raise RuntimeError(
                'physical.signal_timeout_sec must be > 0'
            )

        self._lock = threading.Lock()

        self._last_rising_ns = None
        self._last_pulse_monotonic = None
        self._pulse_width_us = 0.0

        self._running = True

        self._chip = gpiod.Chip(
            self._chip_name
        )

        self._line = self._chip.get_line(
            self._line_offset
        )

        self._line.request(
            consumer='humanoid_futaba_pwm_capture',
            type=gpiod.LINE_REQ_EV_BOTH_EDGES,
        )

        self._thread = threading.Thread(
            target=self._capture_loop,
            name='futaba_pwm_capture',
            daemon=True,
        )

        self._thread.start()

        self._node.get_logger().info(
            'Physical PWM backend started: '
            f'chip={self._chip_name}, '
            f'line={self._line_offset}'
        )

    @staticmethod
    def _event_timestamp_ns(event):
        return (
            int(event.sec) * 1_000_000_000
            + int(event.nsec)
        )

    def _capture_loop(self):
        while self._running:

            try:
                event_available = (
                    self._line.event_wait(
                        sec=0.1
                    )
                )

                if not event_available:
                    continue

                event = self._line.event_read()

                timestamp_ns = (
                    self._event_timestamp_ns(
                        event
                    )
                )

                if (
                    event.type
                    == gpiod.LineEvent.RISING_EDGE
                ):
                    self._last_rising_ns = (
                        timestamp_ns
                    )

                elif (
                    event.type
                    == gpiod.LineEvent.FALLING_EDGE
                ):
                    if self._last_rising_ns is None:
                        continue

                    pulse_ns = (
                        timestamp_ns
                        - self._last_rising_ns
                    )

                    self._last_rising_ns = None

                    if pulse_ns <= 0:
                        continue

                    pulse_width_us = (
                        pulse_ns / 1000.0
                    )

                    with self._lock:
                        self._pulse_width_us = (
                            pulse_width_us
                        )

                        self._last_pulse_monotonic = (
                            time.monotonic()
                        )

            except Exception as exc:
                self._node.get_logger().error(
                    'PWM capture error: '
                    f'{exc}'
                )

                time.sleep(0.1)

    def read(self):
        now = time.monotonic()

        with self._lock:
            pulse_width_us = (
                self._pulse_width_us
            )

            last_pulse = (
                self._last_pulse_monotonic
            )

        signal_present = False

        if last_pulse is not None:
            signal_present = (
                now - last_pulse
                <= self._signal_timeout_sec
            )

        return {
            'signal_present': signal_present,
            'pulse_width_us': pulse_width_us,
        }

    def close(self):
        self._running = False

        if hasattr(self, '_thread'):
            self._thread.join(
                timeout=1.0
            )

        if hasattr(self, '_line'):
            try:
                self._line.release()
            except Exception:
                pass

        if hasattr(self, '_chip'):
            try:
                self._chip.close()
            except Exception:
                pass
