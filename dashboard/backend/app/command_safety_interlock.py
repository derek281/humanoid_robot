"""Centralized dashboard command-safety interlock.

Dashboard 02-21

This is a SOFTWARE / SIMULATION safety coordination layer.

It does not replace:
- physical E-stop hardware,
- actuator safety relays,
- motor-controller safety,
- ros2_control hardware limits.

Important recovery behavior
---------------------------
VELOCITY is allowed through:
- a software operational STOP, and
- an expired command watchdog,

because an accepted velocity command is the currently validated
02-19 recovery mechanism for those two software states.

Hard safety blockers still block VELOCITY.
"""
from __future__ import annotations
from enum import Enum
from threading import RLock
from .operating_mode import operating_mode
from .physical_estop_status import physical_estop_status
from .safety_state import safety_state

class CommandClass(str, Enum):
    STOP = 'STOP'
    VELOCITY = 'VELOCITY'
    ACTION = 'ACTION'

class CommandSafetyInterlock:

    def __init__(self, *, safety_manager=safety_state, mode_manager=operating_mode, physical_provider=physical_estop_status):
        self._lock = RLock()
        self._safety = safety_manager
        self._mode = mode_manager
        self._physical = physical_provider

    def classify(self, method: str, path: str) -> CommandClass | None:
        if method.upper() != 'POST':
            return None
        if path == '/api/commands/stop':
            return CommandClass.STOP
        if path == '/api/commands/velocity':
            return CommandClass.VELOCITY
        if path.startswith('/api/motions/actions/') and path.endswith('/run'):
            return CommandClass.ACTION
        return None

    def evaluate(self, command_class: str | CommandClass) -> dict:
        with self._lock:
            command_class = CommandClass(command_class)
            software = self._safety.status()['software']
            mode = self._mode.status()['mode']
            physical_status = self._physical.status()
            physical = physical_status['physical']
            if command_class == CommandClass.STOP:
                return {'allowed': True, 'command_class': command_class.value, 'reason': 'software STOP is always allowed', 'hard_blockers': [], 'recovery_exceptions': [], 'physical_output': False}
            hard_blockers = []
            severity = software['fault']['severity']
            if severity in ('ERROR', 'CRITICAL'):
                hard_blockers.append('software fault severity ' + severity)
            if software['fall_detected']:
                hard_blockers.append('fall detected')
            if mode == 'FAULT':
                hard_blockers.append('robot operating mode FAULT')
            if mode == 'ESTOP':
                hard_blockers.append('robot operating mode ESTOP')
            if physical['estop_asserted'] is True:
                hard_blockers.append('physical E-stop asserted')
            if physical['estop_latched'] is True:
                hard_blockers.append('physical E-stop latched')
            recovery_exceptions = []
            if software['software_stop_active']:
                if command_class == CommandClass.VELOCITY:
                    recovery_exceptions.append('software STOP recovery velocity permitted')
                else:
                    hard_blockers.append('software operational STOP active')
            if not software['watchdog_ok']:
                if command_class == CommandClass.VELOCITY:
                    recovery_exceptions.append('expired velocity watchdog recovery permitted')
            allowed = len(hard_blockers) == 0
            if allowed:
                reason = 'command passed centralized safety interlock'
            else:
                reason = 'command blocked by centralized safety interlock: ' + '; '.join(hard_blockers)
            return {'allowed': allowed, 'command_class': command_class.value, 'reason': reason, 'hard_blockers': hard_blockers, 'recovery_exceptions': recovery_exceptions, 'software_stop_active': software['software_stop_active'], 'watchdog_ok': software['watchdog_ok'], 'fault_severity': severity, 'fall_detected': software['fall_detected'], 'robot_mode': mode, 'physical_estop_asserted': physical['estop_asserted'], 'physical_estop_latched': physical['estop_latched'], 'physical_feedback_available': physical['feedback_available'], 'physical_validated': physical['validated'], 'physical_output': False}

    def status(self) -> dict:
        return {command.value: self.evaluate(command) for command in (CommandClass.STOP, CommandClass.VELOCITY, CommandClass.ACTION)}
command_safety_interlock = CommandSafetyInterlock()
