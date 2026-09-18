# Layer 09-07.07.10.12 — Real ENCOS Commissioning Blockers

## Current status

Software / MuJoCo qualification:

```text
PASS / CLOSED
```

Static ENCOS deployment preparation:

```text
PASS
```

Real ENCOS commissioning:

```text
PENDING REAL HARDWARE
```

No motor command has been sent by this section.

---

## B01 — NanoPC T6 target hardware

Status: PENDING REAL HARDWARE

Required evidence:
- real NanoPC T6 available
- target Ubuntu / ROS 2 runtime qualified
- deployment bundle transferred and checksum verified

---

## B02 — Physical USB-CAN adapter identity

Status: PENDING REAL HARDWARE

Required evidence:
- two physical single-channel USB-CAN adapters detected
- manufacturer/product/serial identity recorded
- persistent OS naming established
- reboot must not swap logical can0/can1 assignments

Do not rely only on enumeration order.

---

## B03 — SocketCAN interface qualification

Status: PENDING REAL HARDWARE

Required evidence:
- can0 exists
- can1 exists
- both use the required physical CAN bitrate
- interface error counters are clean before motor discovery

No production motor command is permitted during this check.

---

## B04 — Physical actuator identity

Status: PENDING REAL HARDWARE

For all 23 command joints record:
- actual actuator model
- actual actuator ID
- actual CAN bus
- actuator serial number where available

Configured IDs are candidates until physically verified.

---

## B05 — Bus-to-joint mapping

Status: PENDING REAL HARDWARE

Current software candidate:
- can0: 12 joints
- can1: 11 joints

Real wiring must be verified before motion.

---

## B06 — Joint direction

Status: PENDING REAL HARDWARE

Every joint direction must be identified physically.
Do not assume configured direction=1 is correct.

---

## B07 — Mechanical zero / encoder offset

Status: PENDING REAL HARDWARE

Every position_offset_rad must be measured on the real mechanism.
Configured zeros are not approved calibration values.

---

## B08 — Physical position limits

Status: PENDING REAL HARDWARE

Measure safe mechanical limits for all 23 command joints.
Do not set limits_verified=true until all joints are reviewed.

---

## B09 — Velocity limits

Status: PENDING REAL HARDWARE

Values must come from actual actuator specifications
and mechanism constraints, not simulation assumptions.

---

## B10 — Current limits

Status: PENDING REAL HARDWARE

Determine from:
- actual actuator model
- motor driver capability
- wiring
- power system
- thermal constraints

---

## B11 — Torque limits

Status: PENDING REAL HARDWARE

Determine safe per-joint values using actual actuator
and mechanism information.

---

## B12 — Torque constants

Status: PENDING REAL HARDWARE

Every torque constant must come from the actual
installed actuator model/specification.

Keep torque_constants_verified=false until all 23
values have been confirmed.

---

## B13 — Feedback validity

Status: PENDING REAL HARDWARE

Before actuation all 23 actuators must provide:
- finite position
- finite velocity
- correct actuator ID
- correct CAN bus
- fresh communication
- no latched actuator fault

---

## B14 — Physical E-stop

Status: PENDING REAL HARDWARE

The physical E-stop must independently remove joint power.
ROS must not be required for the power cut.

Software trajectory authorization remains JOINT_LIMIT_ONLY.
Physical E-stop authority is separate hardware authority.

---

## B15 — Initial physical motor movement

Status: NOT AUTHORIZED YET

Prerequisites include completion of B01 through B14
as applicable.

Initial commissioning must not begin with a
23-joint walking action.

---

## Production configuration flags

Until physical characterization is complete:

```text
limits_verified=false
torque_constants_verified=false
maintenance_enabled=false
```

Do not change these flags merely to make the driver accept motion.
