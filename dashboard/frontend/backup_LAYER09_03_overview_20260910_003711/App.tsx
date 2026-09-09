import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { api, telemetryWebSocket } from './api';
import type { SafetyStatus } from './api';
import type { JointCommand, MotionAction, Pose, Telemetry } from './types';
import SafetySupervisorPanel from "./components/SafetySupervisorPanel";
import { WalkingRosControlPanel } from "./components/WalkingRosControlPanel";
import { LidarScanCard } from "./components/LidarScanCard";
import { ImuOrientationCard } from "./components/ImuOrientationCard";
import { RealSenseCameraCard } from "./components/RealSenseCameraCard";
import { RealSenseDepthCard } from "./components/RealSenseDepthCard";
import { MicrophoneArrayCard } from "./components/MicrophoneArrayCard";
import { NanoPcComputeCard } from "./components/NanoPcComputeCard";
import { JetsonComputeCard } from "./components/JetsonComputeCard";
import { DistributedHealthCard } from "./components/DistributedHealthCard";
import { FaultHistoryPanel, CommandHistoryPanel, RuntimeConfigPanel, BackendConnectionPanel } from "./components/OperationsPanels";
import { CalibrationJointGraph } from "./components/CalibrationJointGraph";
import { OverviewPerceptionPanel } from "./components/OverviewPerceptionPanel";
import { MotionsTab } from './tabs/MotionsTab';
import RobotFigure from './components/robot/RobotFigure';

const joints = [
  'left_hip_yaw',
  'left_hip_roll',
  'left_hip_pitch',
  'left_knee',
  'left_ankle_pitch',
  'left_ankle_roll',

  'right_hip_yaw',
  'right_hip_roll',
  'right_hip_pitch',
  'right_knee',
  'right_ankle_pitch',
  'right_ankle_roll',

  'waist_yaw',

  'left_shoulder_pitch',
  'left_shoulder_roll',
  'left_shoulder_yaw',
  'left_elbow',
  'left_wrist_yaw',

  'right_shoulder_pitch',
  'right_shoulder_roll',
  'right_shoulder_yaw',
  'right_elbow',
  'right_wrist_yaw',

  'neck_yaw',
  'neck_pitch',
];
const emptyTelemetry: Telemetry = {
  connected:false,timestamp:0,robot_mode:'STANDING',command_source:'JOYSTICK',command:{vx:0,vy:0,wz:0},base:{position:[0,0,.92],quaternion:[1,0,0,0]},
  battery:{percentage:78,voltage:47.6,current:8.2,temperature:34,state:'DISCHARGING',bms_ok:true},safety:{safe:true,estop_ok:true,watchdog_ok:true,fall_detector_ok:true},
  sensors:{imu_hz:249.9,lidar_hz:10,rgb_fps:30,depth_fps:30},compute:{nanopc_cpu:38,nanopc_ram:42,nanopc_temp:57,jetson_cpu:44,jetson_gpu:71,jetson_temp:62},
  joints:joints.map((name,i)=>({name,q:0,q_des:0,dq:0,dq_des:0,kp:i%6===3?180:100,kd:4,tau_ff:0,tau_cmd:0,temperature:39+i%5})),action_player:{state:'IDLE',action_name:null,step_index:0,step_count:0,progress:0},
};

type Tab =
  | 'Overview'
  | 'Motions'
  | 'Calibration'
  | 'Sensors'
  | 'Safety'
  | 'Perception'
  | 'SLAM'
  | 'Log'
  | 'Settings';

const tabs: Array<{
  name: Tab;
  icon: string;
}> = [
  { name: 'Overview', icon: '⌂' },
  { name: 'Motions', icon: '▶' },
  { name: 'Calibration', icon: '◎' },
  { name: 'Sensors', icon: '▣' },
  { name: 'Safety', icon: '♢' },
  { name: 'Perception', icon: '◉' },
  { name: 'SLAM', icon: '◇' },
  { name: 'Log', icon: '▤' },
  { name: 'Settings', icon: '⚙' },
];
const Card=({
  title,
  children,
}:{
  title?: string;
  children: ReactNode;
}) => (
  <section className="card">
    {title && (
      <div className="card-header">
        <div className="card-title-row">
          <span className="card-accent" />
          <h3 className="card-title">
            {title}
          </h3>
        </div>
      </div>
    )}

    <div className="card-content">
      {children}
    </div>
  </section>
);
const Metric=({label,value}:{label:string;value:string})=><div className="metric-box"><span>{label}</span><strong>{value}</strong></div>;

export default function App(){
  const [tab,setTab]=useState<Tab>('Overview'); const [telemetry,setTelemetry]=useState(emptyTelemetry); const [poses,setPoses]=useState<Pose[]>([]); const [actions,setActions]=useState<MotionAction[]>([]); const [online,setOnline]=useState(false); const [logs,setLogs]=useState<string[]>([]); const [preview,setPreview]=useState<JointCommand[]|undefined>();
  const log=(s:string)=>setLogs(v=>[`${new Date().toLocaleTimeString()} ${s}`,...v].slice(0,200));
  const refreshLibraries=async()=>{try{const [p,a,t]=await Promise.all([api.poses(),api.actions(),api.telemetry()]);setPoses(p);setActions(a);setTelemetry(t);setOnline(true)}catch{setOnline(false)}};
  useEffect(()=>{refreshLibraries();let ws:WebSocket|undefined;try{ws=telemetryWebSocket(t=>{setTelemetry(t);setOnline(true)});ws.onerror=()=>setOnline(false)}catch{setOnline(false)}return()=>ws?.close()},[]);
  return (
    <div className="app-shell operations-shell">
      <header className="ops-topbar">
        <div className="ops-brand">
          <div className="ops-brand-mark">H</div>
          <div>
            <h1>Humanoid Robot Dashboard</h1>
            <p>Monitor · Control · Develop</p>
          </div>
        </div>

        <div className="ops-network-strip">
          <div className={`ops-network-chip ${online ? 'is-good' : 'is-warn'}`}>
            <span className="ops-dot" />
            <div>
              <strong>{online ? 'Connected' : 'Backend Offline'}</strong>
              <small>WinDevPC</small>
            </div>
          </div>

          <div className="ops-network-chip">
            <span className="ops-network-icon">⠿</span>
            <div><strong>ROS 2</strong><small>Humble</small></div>
          </div>

          <div className="ops-network-chip">
            <span className="ops-network-icon">≋</span>
            <div><strong>DDS</strong><small>Robot network</small></div>
          </div>

          <div className="ops-network-chip">
            <span className="ops-device-icon">▣</span>
            <div><strong>WinDevPC</strong><small>Dashboard</small></div>
          </div>

          <div className="ops-network-chip">
            <span className="ops-device-icon">▣</span>
            <div><strong>NanoPC T6</strong><small>Control / Safety</small></div>
          </div>

          <div className="ops-network-chip">
            <span className="ops-device-icon">▣</span>
            <div><strong>Jetson Orin NX</strong><small>Perception</small></div>
          </div>
        </div>

        <div className="ops-top-actions">
          <DashboardClock />
          <button
            className="ops-stop-button"
            onClick={async () => {
              try {
                await api.stop();
                log('STOP requested');
              } catch {
                log('STOP backend unavailable');
              }
            }}
          >
            STOP MOTION
          </button>
        </div>
      </header>

      <div className="ops-body">
        <aside className="ops-sidebar">
          <nav className="ops-nav">
            {tabs.map((item) => (
              <button
                key={item.name}
                className={tab === item.name ? 'active' : ''}
                onClick={() => setTab(item.name)}
              >
                <span className="ops-nav-icon">{item.icon}</span>
                <span>{item.name}</span>
              </button>
            ))}
          </nav>

          <div className="ops-sidebar-foot">
            <div className="ops-robot-outline">♙</div>
            <span>HUMANOID</span>
            <small>Distributed robot system</small>
          </div>
        </aside>

        <main className="ops-main">
          {tab === 'Overview' && (
            <Overview t={telemetry} preview={preview} logs={logs} />
          )}

          {tab === 'Motions' && (
            <div className="motions-page-stack">
              <MotionsTab
                t={telemetry}
                poses={poses}
                actions={actions}
                refresh={refreshLibraries}
                log={log}
                preview={preview}
                onPreview={setPreview}
              />

              <details className="ops-advanced">
                <summary>
                  Velocity / Walking Tools
                </summary>

                <div className="ops-advanced-content">
                  <Motion
                    t={telemetry}
                    log={log}
                  />

                  <Walking
                    t={telemetry}
                    actions={actions}
                    log={log}
                  />

                  <WalkingRosControlPanel />
                </div>
              </details>
            </div>
          )}

          {tab === 'Calibration' && (
            <div className="calibration-page-stack">
              <Calibration t={telemetry} log={log} />
              <CalibrationJointGraph telemetry={telemetry} />

              <details className="ops-advanced">
                <summary>Raw joint monitor / state</summary>
                <div className="ops-advanced-content">
                  <JointMonitor t={telemetry} />
                  <State t={telemetry} />
                </div>
              </details>
            </div>
          )}

          {tab === 'Sensors' && (
            <div className="sensors-page-stack">
              <div className="sensors-visual-grid">
                <LidarScanCard />
                <ImuOrientationCard />
              </div>

              <section className="sensors-realsense-section">
                <div className="sensors-realsense-heading">
                  <div>
                    <h3>Intel RealSense D435i</h3>
                    <p>ROS 2 RGB + depth streams received over DDS</p>
                  </div>
                  <span className="dashboard-status-ok">ROS 2 DATA</span>
                </div>

                <div className="sensors-realsense-grid">
                  <div className="sensors-camera-column">
                    <div className="sensors-camera-topic">RGB CAMERA</div>
                    <RealSenseCameraCard />
                  </div>

                  <div className="sensors-camera-column">
                    <div className="sensors-camera-topic">DEPTH CAMERA</div>
                    <RealSenseDepthCard />
                  </div>
                </div>
              </section>

              <MicrophoneArrayCard />
            </div>
          )}

          {tab === 'Safety' && (
            <div className="safety-page-stack">
              <Safety t={telemetry} />
              <FaultHistoryPanel />
            </div>
          )}

          {tab === 'Perception' && (
            <div className="perception-page-stack">
              <div className="ops-page-heading">
                <div>
                  <span>JETSON ORIN NX</span>
                  <h2>Perception</h2>
                  <p>RGB, depth, object detection and perception outputs received through ROS 2 DDS.</p>
                </div>
              </div>
              <OverviewPerceptionPanel />
            </div>
          )}

          {tab === 'SLAM' && (
            <div className="slam-page-stack">
              <div className="ops-page-heading">
                <div>
                  <span>NAVIGATION</span>
                  <h2>SLAM</h2>
                  <p>Mapping and localization workspace using LPX-T1M4 LiDAR data.</p>
                </div>
                <span className="ops-status-chip is-neutral">INTEGRATION</span>
              </div>

              <div className="slam-overview-grid">
                <LidarScanCard />

                <Card title="SLAM Status">
                  <div className="ops-kv-list">
                    <div><span>LiDAR source</span><strong>LPX-T1M4</strong></div>
                    <div><span>Transport</span><strong>ROS 2 DDS</strong></div>
                    <div><span>Localization</span><strong>Pending runtime</strong></div>
                    <div><span>Map server</span><strong>Pending runtime</strong></div>
                  </div>
                </Card>
              </div>
            </div>
          )}

          {tab === 'Log' && (
            <div className="logs-page-stack">
              <Card title="Runtime logs">
                <div className="actions">
                  <button className="button" onClick={() => setLogs([])}>Clear</button>
                </div>
                <pre className="logs">{logs.join('\n') || 'No UI events.'}</pre>
              </Card>
              <CommandHistoryPanel />
            </div>
          )}

          {tab === 'Settings' && (
            <div className="settings-page-stack">
              <div className="ops-page-heading">
                <div>
                  <span>WINDEVPC</span>
                  <h2>Settings</h2>
                  <p>Dashboard runtime configuration, backend connection and diagnostic tools.</p>
                </div>
              </div>

              <RuntimeConfigPanel />
              <BackendConnectionPanel />

              <details className="ops-advanced">
                <summary>Compute and ROS 2 diagnostics</summary>
                <div className="ops-advanced-content">
                  <Compute t={telemetry} />
                  <div className="compute-platform-grid">
                    <NanoPcComputeCard />
                    <JetsonComputeCard />
                  </div>
                  <DistributedHealthCard />
                  <Ros />
                </div>
              </details>
            </div>
          )}
        </main>
      </div>

      <footer className="ops-footer">
        <div>
          <span className={`ops-footer-dot ${online ? 'is-good' : 'is-warn'}`} />
          Network
          <strong>{online ? 'Connected' : 'Disconnected'}</strong>
        </div>
        <div className="ops-footer-spacer" />
        <div>ROS 2</div>
        <div><span className="ops-footer-dot is-good" /> DDS</div>
        <div>23 command joints</div>
        <div>Humanoid Dashboard</div>
      </footer>
    </div>
  );
}

function DashboardClock(){
  const [now,setNow]=useState(()=>new Date());

  useEffect(()=>{
    const timer=window.setInterval(()=>setNow(new Date()),1000);
    return ()=>window.clearInterval(timer);
  },[]);

  return (
    <div className="ops-clock">
      <strong>{now.toLocaleTimeString()}</strong>
      <small>{now.toLocaleDateString()}</small>
    </div>
  );
}

function SafetyOverviewMetric(){
  const [status,setStatus]=useState<SafetyStatus|null>(null);

  useEffect(()=>{
    let active=true;

    const refresh=async()=>{
      try{
        const next=await api.safetyStatus();

        if(active){
          setStatus(next);
        }
      }catch{
        if(active){
          setStatus(null);
        }
      }
    };

    void refresh();

    const timer=window.setInterval(
      ()=>{
        void refresh();
      },
      1000,
    );

    return ()=>{
      active=false;
      window.clearInterval(timer);
    };
  },[]);

  let value='UNKNOWN';

  if(status){
    if(status.summary.overall_safe===true){
      value='SAFE';
    }else if(status.summary.overall_safe===false){
      value='UNSAFE';
    }else if(status.summary.physical_safe===null){
      value='PHYSICAL UNKNOWN';
    }
  }

  return <Metric label="Safety" value={value}/>;
}

function Overview({
  t,
  preview: _preview,
  logs,
}:{
  t:Telemetry;
  preview?:JointCommand[];
  logs:string[];
}){
  const averageJointTemp =
    t.joints.length > 0
      ? t.joints.reduce((sum,joint)=>sum + joint.temperature,0) / t.joints.length
      : 0;

  const maxJointTemp =
    t.joints.length > 0
      ? Math.max(...t.joints.map((joint)=>joint.temperature))
      : 0;

  const batteryDegrees =
    Math.max(0,Math.min(100,Math.round(t.battery.percentage))) * 3.6;

  return (
    <div className="ops-overview">
      <div className="overview-hero-grid">
        <section className="overview-perception-card">
          <div className="overview-card-heading">
            <div>
              <span>JETSON ORIN NX</span>
              <h2>RGB Camera / Depth View</h2>
            </div>
            <span className="ops-status-chip is-good">● LIVE</span>
          </div>
          <OverviewPerceptionPanel />
        </section>

        <section className="overview-panel robot-status-panel">
          <div className="overview-card-heading">
            <div>
              <span>ROBOT</span>
              <h2>Robot Status</h2>
            </div>
            <span className="ops-status-chip is-good">OPERATIONAL</span>
          </div>

          <div className="robot-status-body">
            <RobotFigure size="medium" />

            <div className="ops-kv-list">
              <div><span>Mode</span><strong>{t.robot_mode}</strong></div>
              <div><span>Controller</span><strong>{t.safety.safe ? 'READY' : 'INHIBITED'}</strong></div>
              <div><span>Posture</span><strong>{t.robot_mode}</strong></div>
              <div><span>Balance</span><strong>{t.safety.fall_detector_ok ? 'STABLE' : 'CHECK'}</strong></div>
              <div><span>Action</span><strong>{t.action_player.action_name ?? 'IDLE'}</strong></div>
            </div>
          </div>
        </section>
      </div>

      <div className="overview-system-grid">
        <section className="overview-panel">
          <div className="overview-card-heading">
            <div><span>SAFETY</span><h2>Safety Status</h2></div>
            <span className={`ops-status-chip ${t.safety.safe ? 'is-good' : 'is-danger'}`}>
              {t.safety.safe ? 'ALL CLEAR' : 'ATTENTION'}
            </span>
          </div>

          <div className="ops-kv-list safety-kv">
            <div><span>E-Stop</span><strong>{t.safety.estop_ok ? 'CLEAR' : 'ACTIVE'}</strong></div>
            <div><span>Watchdog</span><strong>{t.safety.watchdog_ok ? 'READY' : 'FAULT'}</strong></div>
            <div><span>Fall detector</span><strong>{t.safety.fall_detector_ok ? 'STABLE' : 'TRIGGERED'}</strong></div>
            <div><span>Overall</span><strong>{t.safety.safe ? 'NORMAL' : 'UNSAFE'}</strong></div>
          </div>
        </section>

        <section className="overview-panel">
          <div className="overview-card-heading">
            <div><span>POWER</span><h2>Battery / BMS</h2></div>
          </div>

          <div className="battery-overview">
            <div
              className="battery-ring"
              style={{
                background:
                  `conic-gradient(#1fd99a 0deg, #2fa8ff ${batteryDegrees}deg, rgba(255,255,255,.08) ${batteryDegrees}deg 360deg)`,
              }}
            >
              <div>
                <strong>{Math.round(t.battery.percentage)}%</strong>
                <span>{t.battery.state}</span>
              </div>
            </div>

            <div className="ops-kv-list">
              <div><span>Voltage</span><strong>{t.battery.voltage.toFixed(1)} V</strong></div>
              <div><span>Current</span><strong>{t.battery.current.toFixed(1)} A</strong></div>
              <div><span>Temperature</span><strong>{t.battery.temperature.toFixed(1)} °C</strong></div>
              <div><span>BMS</span><strong>{t.battery.bms_ok ? 'HEALTHY' : 'FAULT'}</strong></div>
            </div>
          </div>
        </section>

        <section className="overview-panel distributed-health-panel">
          <div className="overview-card-heading">
            <div><span>DISTRIBUTED SYSTEM</span><h2>System Health</h2></div>
          </div>
          <DistributedHealthCard />
        </section>

        <div className="overview-compute-stack">
          <NanoPcComputeCard />
          <JetsonComputeCard />
        </div>
      </div>

      <div className="overview-bottom-grid">
        <section className="overview-panel">
          <div className="overview-card-heading">
            <div><span>JOINTS</span><h2>Joint State Summary</h2></div>
          </div>

          <div className="joint-summary-layout">
            <RobotFigure size="small" />

            <div className="ops-kv-list">
              <div><span>Command joints</span><strong>23</strong></div>
              <div><span>Joint state</span><strong>{t.joints.length > 0 ? 'ACTIVE' : 'WAITING'}</strong></div>
              <div><span>Average temp</span><strong>{averageJointTemp.toFixed(1)} °C</strong></div>
              <div><span>Max temp</span><strong>{maxJointTemp.toFixed(1)} °C</strong></div>
              <div><span>Warnings</span><strong>{maxJointTemp > 75 ? 'CHECK' : '0'}</strong></div>
            </div>
          </div>
        </section>

        <div className="overview-native-card"><ImuOrientationCard /></div>
        <div className="overview-native-card"><LidarScanCard /></div>

        <section className="overview-panel overview-log-panel">
          <div className="overview-card-heading">
            <div><span>WINDEVPC</span><h2>Overview Log</h2></div>
            <span className="ops-status-chip is-good">LIVE</span>
          </div>

          <pre className="overview-log">
            {
              logs.length
                ? logs.slice(0,8).join('\n')
                : [
                    '[INFO] Dashboard initialized',
                    '[INFO] ROS 2 bridge ready',
                    '[INFO] Waiting for distributed telemetry...',
                  ].join('\n')
            }
          </pre>
        </section>
      </div>

      <div className="overview-audio-row">
        <MicrophoneArrayCard />
      </div>
    </div>
  );
}

function Motion({t,log}:{t:Telemetry;log:(s:string)=>void}){const [source,setSource]=useState(t.command_source);const [vx,setVx]=useState(0);const [vy,setVy]=useState(0);const [wz,setWz]=useState(0);const send=async(x=vx,y=vy,z=wz)=>{try{await api.velocity(x,y,z,source);setVx(x);setVy(y);setWz(z);log(`cmd_vel ${source} vx=${x} vy=${y} wz=${z}`)}catch{log('cmd_vel failed')}};return <><div className="grid2"><Card title="Command authority"><label>Active source<select value={source} onChange={e=>setSource(e.target.value)}><option>JOYSTICK</option><option>DASHBOARD</option><option>AUTONOMY</option></select></label><p className="hint">Command manager must arbitrate sources. Do not sum them.</p></Card><Card title="Velocity"><div className="form3"><label>Vx m/s<input type="number" step=".05" value={vx} onChange={e=>setVx(+e.target.value)}/></label><label>Vy m/s<input type="number" step=".05" value={vy} onChange={e=>setVy(+e.target.value)}/></label><label>Wz rad/s<input type="number" step=".05" value={wz} onChange={e=>setWz(+e.target.value)}/></label></div><div className="actions"><button className="button primary" onClick={()=>send()}>Send</button><button className="button" onClick={()=>send(0,0,0)}>Zero</button></div></Card></div><Card title="Dashboard control"><div className="dpad"><button onClick={()=>send(.2,0,0)}>▲ Forward</button><button onClick={()=>send(0,0,.3)}>↺ Turn left</button><button onClick={()=>send(0,0,0)}>■ Stop</button><button onClick={()=>send(0,0,-.3)}>Turn right ↻</button><button onClick={()=>send(-.15,0,0)}>▼ Backward</button></div></Card></>}

type JointGraphSample = {
  q: number;
  q_des: number;
};

type JointGraphHistory = Record<
  string,
  JointGraphSample[]
>;

function JointMonitor({t}:{t:Telemetry}) {
  const [
    selected,
    setSelected,
  ] = useState<Record<string, boolean>>({});

  const [
    history,
    setHistory,
  ] = useState<JointGraphHistory>({});

  /*
   * Keep approximately 10 seconds of history.
   *
   * Telemetry WebSocket rate is approximately 20 Hz:
   *
   *   20 samples/sec * 10 sec = 200 samples
   */
  const MAX_HISTORY = 200;

  useEffect(() => {
    setHistory(previous => {
      const next: JointGraphHistory = {
        ...previous,
      };

      for (const joint of t.joints) {
        const samples = [
          ...(next[joint.name] ?? []),
          {
            q: joint.q,
            q_des: joint.q_des,
          },
        ];

        next[joint.name] =
          samples.slice(-MAX_HISTORY);
      }

      return next;
    });
  }, [t]);

  const selectedJoints =
    t.joints.filter(
      joint => selected[joint.name],
    );

  const toggleJoint = (
    name: string,
  ) => {
    setSelected(previous => ({
      ...previous,
      [name]: !previous[name],
    }));
  };

  const selectAll = () => {
    const next: Record<string, boolean> = {};

    for (const joint of t.joints) {
      next[joint.name] = true;
    }

    setSelected(next);
  };

  const clearAll = () => {
    setSelected({});
  };

  const graphWidth = 1000;
  const graphHeight = 340;

  const buildPath = (
    values: number[],
    minValue: number,
    maxValue: number,
  ) => {
    if (values.length === 0) {
      return '';
    }

    const left = 58;
    const right = 20;
    const top = 24;
    const bottom = 42;

    const usableWidth =
      graphWidth - left - right;

    const usableHeight =
      graphHeight - top - bottom;

    const range =
      Math.max(
        maxValue - minValue,
        0.000001,
      );

    return values
      .map((value, index) => {
        const x =
          values.length === 1
            ? left
            : left
              + (
                  index
                  / (values.length - 1)
                )
                * usableWidth;

        const y =
          top
          + (
              1
              - (
                  value - minValue
                )
                / range
            )
            * usableHeight;

        return (
          `${index === 0 ? 'M' : 'L'}`
          + ` ${x.toFixed(2)}`
          + ` ${y.toFixed(2)}`
        );
      })
      .join(' ');
  };

  return (
    <>
      <Card title="Joint Position Graph">
        <div
          style={{
            display: 'flex',
            gap: '10px',
            alignItems: 'center',
            flexWrap: 'wrap',
            marginBottom: '12px',
          }}
        >
          <button
            className="button"
            onClick={selectAll}
          >
            Check All
          </button>

          <button
            className="button"
            onClick={clearAll}
          >
            Clear All
          </button>

          <span>
            Selected:
            {' '}
            <b>{selectedJoints.length}</b>
            {' / '}
            {t.joints.length}
          </span>

          <span
            style={{
              marginLeft: 'auto',
              fontSize: '12px',
              opacity: 0.8,
            }}
          >
            q = actual position
            {' · '}
            q_des = desired position
          </span>
        </div>

        {selectedJoints.length === 0 && (
          <div
            style={{
              minHeight: '120px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              border:
                '1px solid rgba(255,255,255,0.10)',
              borderRadius: '8px',
              opacity: 0.7,
            }}
          >
            Check a joint in the table below
            to display q and q_des.
          </div>
        )}

        <div
          style={{
            display: 'grid',
            gap: '14px',
          }}
        >
          {selectedJoints.map(joint => {
            const samples =
              history[joint.name] ?? [];

            const allValues =
              samples.flatMap(sample => [
                sample.q,
                sample.q_des,
              ]);

            let minValue =
              allValues.length > 0
                ? Math.min(...allValues)
                : -1.0;

            let maxValue =
              allValues.length > 0
                ? Math.max(...allValues)
                : 1.0;

            if (
              Math.abs(
                maxValue - minValue,
              ) < 0.01
            ) {
              const center =
                (
                  maxValue
                  + minValue
                )
                / 2.0;

              minValue = center - 0.1;
              maxValue = center + 0.1;
            } else {
              const padding =
                (
                  maxValue - minValue
                )
                * 0.10;

              minValue -= padding;
              maxValue += padding;
            }

            const qPath =
              buildPath(
                samples.map(
                  sample => sample.q,
                ),
                minValue,
                maxValue,
              );

            const qDesPath =
              buildPath(
                samples.map(
                  sample => sample.q_des,
                ),
                minValue,
                maxValue,
              );

            const latest =
              samples[
                samples.length - 1
              ];

            return (
              <div
                key={joint.name}
                style={{
                  border:
                    '1px solid rgba(255,255,255,0.10)',
                  borderRadius: '8px',
                  padding: '10px',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent:
                      'space-between',
                    alignItems: 'center',
                    flexWrap: 'wrap',
                    gap: '8px',
                    marginBottom: '6px',
                  }}
                >
                  <strong>
                    {joint.name}
                  </strong>

                  <div
                    style={{
                      display: 'flex',
                      gap: '16px',
                      fontSize: '12px',
                    }}
                  >
                    <span
                      style={{
                        color: '#4fc3f7',
                      }}
                    >
                      ━ q
                      {' '}
                      {latest
                        ? latest.q.toFixed(3)
                        : '---'}
                    </span>

                    <span
                      style={{
                        color: '#ffb74d',
                      }}
                    >
                      ┅ q_des
                      {' '}
                      {latest
                        ? latest.q_des.toFixed(3)
                        : '---'}
                    </span>
                  </div>
                </div>

                <svg
                  viewBox={
                    `0 0 `
                    + `${graphWidth} `
                    + `${graphHeight}`
                  }
                  style={{
                    width: '100%',
                    height: '340px',
                    display: 'block',
                    background:
                      'rgba(0,0,0,0.18)',
                    borderRadius: '6px',
                  }}
                >
                  {/* Horizontal engineering grid */}
                  {Array.from({ length: 11 }).map(
                    (_, gridIndex) => {
                      const top = 24;
                      const bottom = 42;

                      const plotHeight =
                        graphHeight - top - bottom;

                      const y =
                        top
                        + (gridIndex / 10)
                        * plotHeight;

                      return (
                        <line
                          key={`h-grid-${gridIndex}`}
                          x1="58"
                          x2={graphWidth - 20}
                          y1={y}
                          y2={y}
                          stroke={
                            gridIndex === 5
                              ? 'rgba(80,190,255,0.24)'
                              : 'rgba(100,170,230,0.09)'
                          }
                          strokeWidth={
                            gridIndex === 5 ? 1.2 : 1
                          }
                        />
                      );
                    },
                  )}

                  {/* Vertical engineering grid */}
                  {Array.from({ length: 11 }).map(
                    (_, gridIndex) => {
                      const left = 58;
                      const right = 20;

                      const plotWidth =
                        graphWidth - left - right;

                      const x =
                        left
                        + (gridIndex / 10)
                        * plotWidth;

                      return (
                        <line
                          key={`v-grid-${gridIndex}`}
                          x1={x}
                          x2={x}
                          y1="24"
                          y2={graphHeight - 42}
                          stroke={
                            gridIndex === 5
                              ? 'rgba(80,190,255,0.20)'
                              : 'rgba(100,170,230,0.065)'
                          }
                          strokeWidth="1"
                        />
                      );
                    },
                  )}

                  <path
                    d={qPath}
                    fill="none"
                    stroke="#4fc3f7"
                    strokeWidth="2.5"
                  />

                  <path
                    d={qDesPath}
                    fill="none"
                    stroke="#ffb74d"
                    strokeWidth="2.5"
                    strokeDasharray="8 5"
                  />
                </svg>
              </div>
            );
          })}
        </div>
      </Card>

      <Card title="Joint Monitor">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th
                  style={{
                    width: '52px',
                    minWidth: '52px',
                    maxWidth: '52px',
                    textAlign: 'center',
                  }}
                >
                  No.
                </th>

                <th
                  style={{
                    width: '64px',
                    minWidth: '64px',
                    maxWidth: '64px',
                    textAlign: 'center',
                  }}
                >
                  Graph
                </th>

                <th
                  style={{
                    minWidth: '160px',
                  }}
                >
                  Joint
                </th>
                <th>q</th>
                <th>q_des</th>
                <th>error</th>
                <th>dq</th>
                <th>Kp</th>
                <th>Kd</th>
                <th>tau_ff</th>
                <th>tau_cmd</th>
                <th>Temp</th>
              </tr>
            </thead>

            <tbody>
              {t.joints.map(
                (j, index) => (
                  <tr key={j.name}>
                    <td
                      style={{
                        width: '52px',
                        minWidth: '52px',
                        maxWidth: '52px',
                        textAlign: 'center',
                      }}
                    >
                      {index + 1}
                    </td>

                    <td
                      style={{
                        width: '64px',
                        minWidth: '64px',
                        maxWidth: '64px',
                        textAlign: 'center',
                        paddingLeft: '6px',
                        paddingRight: '6px',
                      }}
                    >
                      <input
                        type="checkbox"
                        checked={
                          Boolean(
                            selected[j.name],
                          )
                        }
                        onChange={() =>
                          toggleJoint(
                            j.name,
                          )
                        }
                        aria-label={
                          `Show graph for ${j.name}`
                        }
                      />
                    </td>

                    <td>
                      {j.name}
                    </td>

                    <td>
                      {j.q.toFixed(3)}
                    </td>

                    <td>
                      {j.q_des.toFixed(3)}
                    </td>

                    <td>
                      {
                        (
                          j.q_des
                          - j.q
                        ).toFixed(3)
                      }
                    </td>

                    <td>
                      {j.dq.toFixed(3)}
                    </td>

                    <td>
                      {j.kp.toFixed(1)}
                    </td>

                    <td>
                      {j.kd.toFixed(1)}
                    </td>

                    <td>
                      {j.tau_ff.toFixed(2)}
                    </td>

                    <td>
                      {j.tau_cmd.toFixed(2)}
                    </td>

                    <td>
                      {j.temperature.toFixed(1)}
                      °C
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}

function Calibration({t,log}:{t:Telemetry;log:(s:string)=>void}){const [backendState,setBackendState]=useState<Awaited<ReturnType<typeof api.calibrationStatus>>|null>(null);const [calibrationBusy,setCalibrationBusy]=useState(false);const [joint,setJoint]=useState(t.joints[0]?.name??'left_knee');const current=t.joints.find(j=>j.name===joint);const [q,setQ]=useState(0);const [kp,setKp]=useState(10);const [kd,setKd]=useState(1);const [ff,setFf]=useState(0);

const refreshCalibrationState=async()=>{
  const state=await api.calibrationStatus();
  setBackendState(state);
  return state;
};

useEffect(()=>{
  void refreshCalibrationState().catch(()=>{
    log('Calibration status failed');
  });
},[]);

const enabled=
  backendState?.state==='CALIBRATING'
  && backendState.selected_joint===joint
  && backendState.command_allowed===true;
return <><Card title="Joint Calibration"><div className="actions"><button
  className="button primary"
  disabled={calibrationBusy}
  onClick={async()=>{
    setCalibrationBusy(true);

    try{
      const state=await api.calibrationStatus();

      if(state.state==='DISABLED'){
        await api.calibrationEnter();
        await api.calibrationSelect(joint);

        log(`Calibration backend enabled ${joint}`);
      }else{
        await api.calibrationExit();

        log('Calibration backend disabled');
      }

      await refreshCalibrationState();
    }catch{
      log('Calibration state transition failed');

      try{
        await refreshCalibrationState();
      }catch{
        // Status refresh failure is already represented
        // by the UI remaining non-commandable.
      }
    }finally{
      setCalibrationBusy(false);
    }
  }}
>
  {backendState?.state==='CALIBRATING'
    ?'EXIT CALIBRATION'
    :'ENTER CALIBRATION'}
</button><span className="hint">Starter backend is simulation-only. Physical mode must be gated by Layer 04.</span></div></Card><div className="grid2"><Card title="Selected joint"><label>Joint<select
  value={joint}
  disabled={
    calibrationBusy
    || (
      backendState!==null
      && backendState.state!=='DISABLED'
    )
  }
  onChange={e=>setJoint(e.target.value)}
>{t.joints.map(j=><option key={j.name}>{j.name}</option>)}</select></label><p>Current q: <b>{current?.q.toFixed(3)??'—'} rad</b></p><p>Temperature: <b>{current?.temperature.toFixed(1)??'—'}°C</b></p></Card><Card title="Reduced test command"><div className="form2"><label>q_des<input type="number" step=".01" value={q} onChange={e=>setQ(+e.target.value)}/></label><label>Kp<input type="number" value={kp} onChange={e=>setKp(+e.target.value)}/></label><label>Kd<input type="number" value={kd} onChange={e=>setKd(+e.target.value)}/></label><label>tau_ff<input type="number" value={ff} onChange={e=>setFf(+e.target.value)}/></label></div><button
  disabled={!enabled || calibrationBusy}
  className="button"
  onClick={async()=>{
    try{
      await api.calibrationCommand({
        joint,
        q_des:q,
        kp,
        kd,
        tau_ff:ff,
      });

      log(`Calibration command ${joint}`);

      await refreshCalibrationState();
    }catch{
      log('Calibration command failed');

      try{
        await refreshCalibrationState();
      }catch{
        // Keep Move disabled if backend state
        // cannot be confirmed.
      }
    }
  }}
>
  Move
</button></Card></div></>}

function Walking({t,actions,log}:{t:Telemetry;actions:MotionAction[];log:(s:string)=>void}){const walking=actions.filter(a=>a.category.toLowerCase().includes('walk'));return <><div className="summary-grid"><Metric label="Player" value={t.action_player.state}/><Metric label="Action" value={t.action_player.action_name??'—'}/><Metric label="Step" value={`${t.action_player.step_index}/${t.action_player.step_count}`}/><Metric label="Progress" value={`${Math.round(t.action_player.progress*100)}%`}/></div><Card title="Walking actions"><div className="action-grid">{walking.map(a=><button key={a.id} onClick={async()=>{try{const r=await api.runAction(a.id);log(r.message)}catch{log('Action run failed')}}}><b>{a.name}</b><span>{a.steps.length} poses · {a.loopable?'loopable':'one shot'}</span></button>)}</div></Card></>}
function State({t}:{t:Telemetry}){return <div className="grid3"><Card><Metric label="Base position" value={t.base.position.map(x=>x.toFixed(2)).join(' / ')}/></Card><Card><Metric label="Command vx" value={`${t.command.vx.toFixed(2)} m/s`}/></Card><Card><Metric label="Joint count" value={`${t.joints.length}`}/></Card></div>}
function Safety(_props:{t:Telemetry}){
  const [status,setStatus]=useState<SafetyStatus|null>(null);
  const [error,setError]=useState<string|null>(null);

  useEffect(()=>{
    let active=true;

    const refresh=async()=>{
      try{
        const next=await api.safetyStatus();

        if(active){
          setStatus(next);
          setError(null);
        }
      }catch{
        if(active){
          setStatus(null);
          setError('Safety API unavailable');
        }
      }
    };

    void refresh();

    const timer=window.setInterval(
      ()=>{
        void refresh();
      },
      1000,
    );

    return ()=>{
      active=false;
      window.clearInterval(timer);
    };
  },[]);


  const stateText=(value:boolean|null)=>{
    if(value===null){
      return 'UNKNOWN';
    }

    return value ? 'YES' : 'NO';
  };


  const safetyText=(value:boolean|null)=>{
    if(value===null){
      return 'UNKNOWN';
    }

    return value ? 'SAFE' : 'UNSAFE';
  };


  if(!status){
    return (
      <Card title="Canonical Safety Status">
        <p>
          <b>{error ?? 'Loading safety status...'}</b>
        </p>

        <p className="hint">
          No physical safety state is assumed while
          canonical safety data is unavailable.
        </p>
      </Card>
    );
  }


  return (
    <>
      <div className="summary-grid">
        <Metric
          label="Overall safety"
          value={safetyText(status.summary.overall_safe)}
        />

        <Metric
          label="Software safety"
          value={
            status.summary.software_safe
              ? 'OK'
              : 'BLOCKED'
          }
        />

        <Metric
          label="Physical safety"
          value={safetyText(status.summary.physical_safe)}
        />

        <Metric
          label="Robot mode"
          value={status.robot_mode}
        />
      </div>


      <div className="grid2">

        <Card title="Software Safety">
          <p>
            Software STOP:
            {' '}
            <b>
              {status.software.software_stop_active
                ? 'ACTIVE'
                : 'INACTIVE'}
            </b>
          </p>

          <p>
            Watchdog:
            {' '}
            <b>
              {status.software.watchdog_ok
                ? 'OK'
                : 'FAULT'}
            </b>
          </p>

          <p>
            Fall detected:
            {' '}
            <b>
              {status.software.fall_detected
                ? 'YES'
                : 'NO'}
            </b>
          </p>

          <p>
            Fault severity:
            {' '}
            <b>
              {status.software.fault.severity}
            </b>
          </p>

          <p>
            Fault code:
            {' '}
            <b>
              {status.software.fault.code ?? 'none'}
            </b>
          </p>

          <p>
            Operational commands:
            {' '}
            <b>
              {status.software.operational_allowed
                ? 'ALLOWED'
                : 'BLOCKED'}
            </b>
          </p>
        </Card>


        <Card title="Physical Safety — NOT VALIDATED">
          <p>
            Feedback available:
            {' '}
            <b>
              {status.physical.feedback_available
                ? 'YES'
                : 'NO'}
            </b>
          </p>

          <p>
            Physical validation:
            {' '}
            <b>
              {status.physical.validated
                ? 'VALIDATED'
                : 'NOT VALIDATED'}
            </b>
          </p>

          <p>
            E-stop asserted:
            {' '}
            <b>
              {stateText(
                status.physical.estop_asserted
              )}
            </b>
          </p>

          <p>
            E-stop latched:
            {' '}
            <b>
              {stateText(
                status.physical.estop_latched
              )}
            </b>
          </p>

          <p>
            E-stop reset permitted:
            {' '}
            <b>
              {stateText(
                status.physical.estop_reset_permitted
              )}
            </b>
          </p>

          <p>
            Motor enable feedback:
            {' '}
            <b>
              {stateText(
                status.physical.motor_enable_feedback
              )}
            </b>
          </p>

          <p>
            Motor safety gate closed:
            {' '}
            <b>
              {stateText(
                status.physical.motor_safety_gate_closed
              )}
            </b>
          </p>
        </Card>

      </div>


      <div className="grid2">

        <SafetySupervisorPanel />
        <Card title="Safety Interpretation">
          <p>
            Backend summary:
            {' '}
            <b>
              {status.summary.state}
            </b>
          </p>

          <p>
            Software safe:
            {' '}
            <b>
              {safetyText(
                status.summary.software_safe
              )}
            </b>
          </p>

          <p>
            Physical safe:
            {' '}
            <b>
              {safetyText(
                status.summary.physical_safe
              )}
            </b>
          </p>

          <p>
            Overall safe:
            {' '}
            <b>
              {safetyText(
                status.summary.overall_safe
              )}
            </b>
          </p>
        </Card>


        <Card title="Dashboard Safety Authority">
          <p>
            Clear physical E-stop:
            {' '}
            <b>
              {status.dashboard_authority
                .can_clear_physical_estop
                ? 'ALLOWED'
                : 'FORBIDDEN'}
            </b>
          </p>

          <p>
            Override motor safety gate:
            {' '}
            <b>
              {status.dashboard_authority
                .can_override_motor_safety_gate
                ? 'ALLOWED'
                : 'FORBIDDEN'}
            </b>
          </p>

          <p>
            Physical output:
            {' '}
            <b>
              {status.physical_output
                ? 'ENABLED'
                : 'DISABLED'}
            </b>
          </p>
        </Card>

      </div>


      <Card title="Safety Warning">
        <p>
          <b>
            {status.warning}
          </b>
        </p>

        <p className="hint">
          UNKNOWN physical safety is intentionally not
          represented as SAFE.
        </p>
      </Card>
    </>
  );
}


function Compute({t}:{t:Telemetry}){return <div className="grid3"><Card title="NanoPC T6"><p>CPU {t.compute.nanopc_cpu.toFixed(0)}%</p><p>RAM {t.compute.nanopc_ram.toFixed(0)}%</p><p>{t.compute.nanopc_temp.toFixed(0)}°C</p></Card><Card title="Jetson Orin NX"><p>CPU {t.compute.jetson_cpu.toFixed(0)}%</p><p>GPU {t.compute.jetson_gpu.toFixed(0)}%</p><p>{t.compute.jetson_temp.toFixed(0)}°C</p></Card><Card title="Battery / BMS"><p>{Math.round(t.battery.percentage)}% · {t.battery.voltage.toFixed(1)} V</p><p>{t.battery.current.toFixed(1)} A · {t.battery.temperature.toFixed(1)}°C</p><p>{t.battery.state}</p></Card></div>}
function Ros(){return <Card title="ROS 2 Integration"><p>The ROS package <code>humanoid_dashboard_bridge</code> aggregates selected state onto <code>/humanoid/dashboard/telemetry_json</code>.</p><p className="hint">The starter FastAPI runtime remains simulated. Connect it to a ROS-side IPC/service/action gateway only after Layer 04/05 contracts are finalized.</p></Card>}
