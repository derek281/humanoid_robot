"""Remember observed task states and answer explicit ROS queries."""

import os
from pathlib import Path
import sqlite3

from humanoid_skill_interfaces.msg import SkillCommand
from humanoid_skill_interfaces.srv import GetTaskMemory, UpdateTaskMemory
from rcl_interfaces.msg import ParameterDescriptor
import rclpy
from rclpy.node import Node

from .task_store import TaskStore


class TaskMemoryNode(Node):
    """Store decoded commands and let lifecycle producers report their observations."""

    def __init__(self):
        """Create the task store, command subscription, and query and update services."""
        super().__init__('task_memory_node')
        read_only = ParameterDescriptor(read_only=True)
        state_dir = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state')
        default = str(state_dir / 'humanoid_robot' / 'task_memory.sqlite3')
        path = self.declare_parameter('database_path', default, read_only).value
        max_tasks = self.declare_parameter('max_tasks', 512, read_only).value
        self.store = TaskStore(path, max_tasks)
        self.create_subscription(SkillCommand, '/skills/command_candidate', self.on_command, 10)
        self.create_service(GetTaskMemory, '/ai/task_memory/get', self.on_get)
        self.create_service(UpdateTaskMemory, '/ai/task_memory/update', self.on_update)

    def on_command(self, command):
        """Remember a decoded candidate without publishing or executing it."""
        try:
            accepted, reason = self.store.record(command)
        except sqlite3.Error as error:
            self.get_logger().error(f'Could not store skill candidate: {error}')
            return
        if not accepted:
            self.get_logger().warning(f'Ignored skill candidate: {reason}')

    def on_get(self, request, response):
        """Return recent task context or one exact task."""
        try:
            response.success, response.reason, response.tasks = self.store.get(
                request.source, request.request_id, request.limit,
            )
        except (sqlite3.Error, ValueError, TypeError, AssertionError) as error:
            self.get_logger().error(f'Could not read task memory: {error}')
            response.success, response.reason = False, 'storage_error'
        return response

    def on_update(self, request, response):
        """Record an observed confirmation, execution state, or outcome."""
        try:
            response.accepted, response.reason = self.store.update(
                request.source, request.request_id, request.state, request.reason,
                request.expected_candidate if request.verify_candidate else None,
            )
        except sqlite3.Error as error:
            self.get_logger().error(f'Could not update task memory: {error}')
            response.accepted, response.reason = False, 'storage_error'
        return response


def main(args=None):
    """Run the task memory node and close its database on shutdown."""
    rclpy.init(args=args)
    try:
        node = TaskMemoryNode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        finally:
            node.store.close()
            node.destroy_node()
    finally:
        rclpy.try_shutdown()
