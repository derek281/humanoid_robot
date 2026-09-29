export type JointCommand = {
  joint_name: string;
  position: number;
  velocity?: number | null;
  kp?: number | null;
  kd?: number | null;
  tau_ff?: number | null;
};

export type Pose = {
  id: number;
  name: string;
  description: string;
  category: string;
  default_duration: number;
  version: number;
  joints: JointCommand[];
};

export type ActionStep = {
  sequence: number;
  pose_id: number;
  pose_name?: string;
  duration: number;
  interpolation: 'linear' | 'cubic' | 'quintic' | 'minimum_jerk';
  support_state?: string | null;
};

export type MotionAction = {
  id: number;
  name: string;
  description: string;
  category: string;
  action_type: string;
  loopable: boolean;
  version: number;
  steps: ActionStep[];
};

export type JointState = {
  name: string;
  q: number;
  q_des: number;
  dq: number;
  dq_des: number;
  kp: number;
  kd: number;
  tau_ff: number;
  tau_cmd: number;
  tau_measured?: number;
  temperature: number;
  current_a?: number | null;
  estimated_torque_nm?: number | null;
  estimated_torque_raw_nm?: number | null;
  torque_verified?: boolean;
  motor_temperature_c?: number | null;
  mos_temperature_c?: number | null;
  joint_aux_fresh?: boolean;
};

export type BaseState = {
  position: [number, number, number];
  quaternion: [number, number, number, number];
};

export type Telemetry = {
  connected: boolean;
  timestamp: number;
  robot_mode: string;
  command_source: string;
  command: { vx: number; vy: number; wz: number };
  base: BaseState;
  battery: {
    percentage: number | null;
    voltage: number | null;
    current: number | null;
    temperature: number | null;

    state: string;
    bms_ok: boolean;

    present: boolean;
    input_fresh: boolean;
    state_valid: boolean;

    health_state: number;
    health_state_name: string;
    status_message: string;
  };
  safety: { safe: boolean; estop_ok: boolean; watchdog_ok: boolean; fall_detector_ok: boolean };
  sensors: { imu_hz: number; lidar_hz: number; rgb_fps: number; depth_fps: number };
  compute: { nanopc_cpu: number; nanopc_ram: number; nanopc_temp: number; jetson_cpu: number; jetson_gpu: number; jetson_temp: number };
  joints: JointState[];
  action_player: { state: string; action_name: string | null; step_index: number; step_count: number; progress: number };
};
