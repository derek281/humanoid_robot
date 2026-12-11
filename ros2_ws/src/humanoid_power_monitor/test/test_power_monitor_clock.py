"""Check telemetry invalidation across simulation clock resets."""

from types import SimpleNamespace

import rclpy
from rclpy.clock import ClockType
from rclpy.time import Time
from sensor_msgs.msg import BatteryState

from humanoid_control_msgs.msg import PowerState
from humanoid_power_monitor.power_monitor_node import PowerMonitorNode


def test_backward_clock_jump_requires_new_battery_sample():
    """Discard old telemetry even when its receipt time precedes the new clock."""
    rclpy.init(args=['--ros-args', '-p', 'use_sim_time:=true'])
    node = PowerMonitorNode()
    try:
        published = []
        node._power_publisher = SimpleNamespace(publish=published.append)
        clock = node.get_clock()
        clock.set_ros_time_override(Time(seconds=10.0, clock_type=ClockType.ROS_TIME))
        battery = BatteryState(present=True, voltage=49.0, current=-2.0, percentage=0.6)
        node._battery_callback(battery)
        clock.set_ros_time_override(Time(seconds=10.5, clock_type=ClockType.ROS_TIME))
        node._publish_state()
        assert published[-1].health_state == PowerState.HEALTH_NORMAL

        clock.set_ros_time_override(Time(seconds=10.25, clock_type=ClockType.ROS_TIME))
        node._publish_state()
        assert published[-1].health_state == PowerState.HEALTH_UNKNOWN
        assert not published[-1].input_fresh
        assert not published[-1].state_valid

        clock.set_ros_time_override(Time(seconds=11.0, clock_type=ClockType.ROS_TIME))
        node._battery_callback(battery)
        node._publish_state()
        assert published[-1].health_state == PowerState.HEALTH_NORMAL
        assert published[-1].state_valid
    finally:
        node.destroy_node()
        rclpy.shutdown()
