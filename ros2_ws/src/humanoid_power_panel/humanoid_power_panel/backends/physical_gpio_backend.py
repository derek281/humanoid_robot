try:
    import gpiod
except ImportError:
    gpiod = None


class PhysicalGpioBackend:
    """
    NanoPC T6 physical power-panel backend.

    Shutdown button:
        active-low GPIO input

    Boot lamp:
        GPIO output driving an external transistor/MOSFET
    """

    def __init__(self, node):
        self._node = node

        if gpiod is None:
            raise RuntimeError(
                'Python gpiod module is not available'
            )

        self._chip_name = str(
            node.get_parameter(
                'physical.gpio_chip'
            ).value
        )

        self._shutdown_line_offset = int(
            node.get_parameter(
                'physical.shutdown_line_offset'
            ).value
        )

        self._lamp_line_offset = int(
            node.get_parameter(
                'physical.lamp_line_offset'
            ).value
        )

        self._shutdown_active_low = bool(
            node.get_parameter(
                'physical.shutdown_active_low'
            ).value
        )

        self._lamp_active_high = bool(
            node.get_parameter(
                'physical.lamp_active_high'
            ).value
        )

        if self._shutdown_line_offset < 0:
            raise RuntimeError(
                'physical.shutdown_line_offset '
                'has not been configured'
            )

        if self._lamp_line_offset < 0:
            raise RuntimeError(
                'physical.lamp_line_offset '
                'has not been configured'
            )

        if (
            self._shutdown_line_offset
            == self._lamp_line_offset
        ):
            raise RuntimeError(
                'Shutdown input and lamp output '
                'cannot use the same GPIO line'
            )

        self._chip = gpiod.Chip(
            self._chip_name
        )

        self._shutdown_line = (
            self._chip.get_line(
                self._shutdown_line_offset
            )
        )

        self._lamp_line = (
            self._chip.get_line(
                self._lamp_line_offset
            )
        )

        self._shutdown_line.request(
            consumer='humanoid_shutdown_button',
            type=gpiod.LINE_REQ_DIR_IN,
        )

        lamp_initial = (
            0 if self._lamp_active_high else 1
        )

        self._lamp_line.request(
            consumer='humanoid_boot_lamp',
            type=gpiod.LINE_REQ_DIR_OUT,
            default_vals=[
                lamp_initial
            ],
        )

        self._lamp_on = False

        self._node.get_logger().info(
            'Physical power-panel GPIO backend started: '
            f'chip={self._chip_name}, '
            f'shutdown_line={self._shutdown_line_offset}, '
            f'lamp_line={self._lamp_line_offset}'
        )

    def read_shutdown_button(self):
        raw = int(
            self._shutdown_line.get_value()
        )

        if self._shutdown_active_low:
            return raw == 0

        return raw != 0

    def set_boot_lamp(self, enabled):
        enabled = bool(enabled)

        if self._lamp_active_high:
            raw = 1 if enabled else 0
        else:
            raw = 0 if enabled else 1

        self._lamp_line.set_value(
            raw
        )

        self._lamp_on = enabled

    def boot_lamp_state(self):
        return self._lamp_on

    def close(self):
        # Turn lamp off before releasing GPIO.
        try:
            self.set_boot_lamp(False)
        except Exception:
            pass

        try:
            self._shutdown_line.release()
        except Exception:
            pass

        try:
            self._lamp_line.release()
        except Exception:
            pass

        try:
            self._chip.close()
        except Exception:
            pass
