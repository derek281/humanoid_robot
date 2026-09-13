class VirtualPwmBackend:
    """Virtual Futaba conventional-channel PWM source."""

    def __init__(self, node):
        self._node = node

    def read(self):
        signal_present = bool(
            self._node.get_parameter(
                'virtual.signal_present'
            ).value
        )

        pulse_width_us = float(
            self._node.get_parameter(
                'virtual.pulse_width_us'
            ).value
        )

        return {
            'signal_present': signal_present,
            'pulse_width_us': pulse_width_us,
        }
