class VirtualEstopBackend:
    """Virtual Layer 02-13 E-stop hardware backend."""

    def __init__(self, node):
        self._node = node

    def read(self):
        return {
            'hardware_online': bool(
                self._node.get_parameter(
                    'virtual.hardware_online'
                ).value
            ),

            'estop_pressed': bool(
                self._node.get_parameter(
                    'virtual.estop_pressed'
                ).value
            ),

            'safety_relay_ok': bool(
                self._node.get_parameter(
                    'virtual.safety_relay_ok'
                ).value
            ),

            'reset_required': bool(
                self._node.get_parameter(
                    'virtual.reset_required'
                ).value
            ),

            'contactor_closed': bool(
                self._node.get_parameter(
                    'virtual.contactor_closed'
                ).value
            ),
        }

    def close(self):
        pass
