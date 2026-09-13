class VirtualGpioBackend:
    """Virtual NanoPC power-panel GPIO backend."""

    def __init__(self, node):
        self._node = node
        self._lamp_on = False

    def read_shutdown_button(self):
        return bool(
            self._node.get_parameter(
                'virtual.shutdown_button_pressed'
            ).value
        )

    def set_boot_lamp(self, enabled):
        self._lamp_on = bool(enabled)

    def boot_lamp_state(self):
        return self._lamp_on

    def close(self):
        self._lamp_on = False
