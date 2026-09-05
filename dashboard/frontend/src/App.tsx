import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { api, telemetryWebSocket } from './api';
import type { SafetyStatus } from './api';
import { DashboardSensorRail } from './components/DashboardSensorRail';
import MujocoViewer from './components/MujocoViewer';
import type { ActionStep, JointCommand, MotionAction, Pose, Telemetry } from './types';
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
import { MujocoLauncher } from "./components/MujocoLauncher";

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

type Tab='Overview'|'Motion'|'Motions'|'Joints'|'Calibration'|'Walking'|'Sensors'|'State'|'Safety'|'Compute'|'ROS 2'|'Logs';
const tabs:Tab[]=['Overview','Motion','Motions','Joints','Calibration','Walking','Sensors','State','Safety','Compute','ROS 2','Logs'];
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
  return <div className="app-shell">
    <header className="topbar"><div><h1>Humanoid Robot</h1><div className="header-badges"><span className={online?'badge good':'badge warn'}>{online?'CONNECTED':'LOCAL SIM'}</span><span className="badge">MODE {telemetry.robot_mode}</span><span className="badge">SOURCE {telemetry.command_source}</span><span className="badge">BAT {Math.round(telemetry.battery.percentage)}%</span></div></div><button className="button danger" onClick={async()=>{try{await api.stop();log('STOP requested')}catch{log('STOP backend unavailable')}}}>STOP MOTION</button></header>
    <nav className="tabs">{tabs.map(t=><button key={t} className={tab===t?'active':''} onClick={()=>setTab(t)}>{t}</button>)}</nav>
    <main>
      {tab==='Overview'&&<Overview t={telemetry} preview={preview}/>} {tab==='Motion'&&<Motion t={telemetry} log={log}/>} {tab==='Motions'&&<Motions t={telemetry} poses={poses} actions={actions} refresh={refreshLibraries} log={log} preview={preview} onPreview={setPreview}/>} {tab==='Joints'&&<JointMonitor t={telemetry}/>} {
        tab==='Calibration'
        &&
        <div className="calibration-page-stack">

          <Calibration t={telemetry} log={log}/>

          <CalibrationJointGraph
            telemetry={telemetry}
          />

        </div>
      } {
        tab==='Walking'
        &&
        <div className="walking-page-stack">

          <Walking
            t={telemetry}
            actions={actions}
            log={log}
          />

          <WalkingRosControlPanel />

        </div>
      } {
        tab==='Sensors'
        &&
        <div className="sensors-page-stack">
<div className="sensors-visual-grid">

            <LidarScanCard />

            <ImuOrientationCard />

          </div>


          <section
            className="sensors-realsense-section"
          >

            <div
              className="sensors-realsense-heading"
            >

              <div>

                <h3>
                  Intel RealSense D435i
                </h3>

                <p>
                  Virtual ROS 2 image_raw streams
                </p>

              </div>


              <span
                className="dashboard-status-ok"
              >
                VIRTUAL ONLINE
              </span>

            </div>


            <div
              className="sensors-realsense-grid"
            >

              <div
                className="sensors-camera-column"
              >

                <div
                  className="sensors-camera-topic"
                >
                  COLOR · /dashboard_bridge/virtual/realsense/color/image_raw
                </div>

                <RealSenseCameraCard />

              </div>


              <div
                className="sensors-camera-column"
              >

                <div
                  className="sensors-camera-topic"
                >
                  DEPTH · /dashboard_bridge/virtual/realsense/depth/image_raw
                </div>

                <RealSenseDepthCard />

              </div>

            </div>

          </section>

          <MicrophoneArrayCard />

        </div>
      } {tab==='State'&&<State t={telemetry}/>} {
        tab==='Safety'
        &&
        <div className="safety-page-stack">

          <Safety t={telemetry}/>

          <FaultHistoryPanel />

        </div>
      } {
        tab==='Compute'
        &&
        <div className="compute-page-stack">

          <Compute
            t={telemetry}
          />

          <div className="compute-platform-grid">

            <NanoPcComputeCard />

            <JetsonComputeCard />

          </div>

          <DistributedHealthCard />

        </div>
      } {tab==='ROS 2'&&<Ros/>} {
        tab==='Logs'
        &&
        <div className="logs-page-stack">

          <Card title="Runtime logs"><button className="button" onClick={()=>setLogs([])}>Clear</button><pre className="logs">{logs.join('\n')||'No UI events.'}</pre></Card>

          <CommandHistoryPanel />

          <RuntimeConfigPanel />

          <BackendConnectionPanel />

        </div>
      }
    </main>
    <footer>NanoPC T6 ● &nbsp; Jetson Orin NX ● &nbsp; Safety MCU ● &nbsp; DDS ● &nbsp; MuJoCo/WASM in browser</footer>
  </div>;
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
  preview,
}:{
  t:Telemetry;
  preview?:JointCommand[];
}){

  return (
    <>
      <div className="summary-grid">
        <Metric
          label="Robot"
          value={t.robot_mode}
        />

        <SafetyOverviewMetric />

        <Metric
          label="Battery"
          value={`${Math.round(t.battery.percentage)}%`}
        />

        <Metric
          label="Action"
          value={
            t.action_player.action_name
            ??
            'IDLE'
          }
        />
      </div>


      <div className="dashboard-section-grid">

        {/* Dashboard 02-80.3 MuJoCo hidden: model is not the physical humanoid */}
{false && (
  <MujocoViewer
          telemetry={t}
          previewJoints={preview}
        />
)}


        <OverviewPerceptionPanel />

      </div>


      <Card title="Subsystem health">

        <div className="health-grid">

          <span>
            GX5-25
            {' '}
            <b>
              {t.sensors.imu_hz.toFixed(1)} Hz
            </b>
          </span>


          <span>
            LPX-T1M4
            {' '}
            <b>
              {t.sensors.lidar_hz.toFixed(1)} Hz
            </b>
          </span>


          <span>
            RealSense
            {' '}
            <b>
              HEALTHY
            </b>
          </span>


          <span>
            NanoPC
            {' '}
            <b>
              {t.compute.nanopc_cpu.toFixed(0)}% CPU
            </b>
          </span>


          <span>
            Jetson
            {' '}
            <b>
              {t.compute.jetson_gpu.toFixed(0)}% GPU
            </b>
          </span>


          <span>
            BMS
            {' '}
            <b>
              {
                t.battery.bms_ok
                ?
                'OK'
                :
                'FAULT'
              }
            </b>
          </span>

        </div>

      </Card>
    </>
  );
}

function Motion({t,log}:{t:Telemetry;log:(s:string)=>void}){const [source,setSource]=useState(t.command_source);const [vx,setVx]=useState(0);const [vy,setVy]=useState(0);const [wz,setWz]=useState(0);const send=async(x=vx,y=vy,z=wz)=>{try{await api.velocity(x,y,z,source);setVx(x);setVy(y);setWz(z);log(`cmd_vel ${source} vx=${x} vy=${y} wz=${z}`)}catch{log('cmd_vel failed')}};return <><div className="grid2"><Card title="Command authority"><label>Active source<select value={source} onChange={e=>setSource(e.target.value)}><option>JOYSTICK</option><option>DASHBOARD</option><option>AUTONOMY</option></select></label><p className="hint">Command manager must arbitrate sources. Do not sum them.</p></Card><Card title="Velocity"><div className="form3"><label>Vx m/s<input type="number" step=".05" value={vx} onChange={e=>setVx(+e.target.value)}/></label><label>Vy m/s<input type="number" step=".05" value={vy} onChange={e=>setVy(+e.target.value)}/></label><label>Wz rad/s<input type="number" step=".05" value={wz} onChange={e=>setWz(+e.target.value)}/></label></div><div className="actions"><button className="button primary" onClick={()=>send()}>Send</button><button className="button" onClick={()=>send(0,0,0)}>Zero</button></div></Card></div><Card title="Dashboard control"><div className="dpad"><button onClick={()=>send(.2,0,0)}>▲ Forward</button><button onClick={()=>send(0,0,.3)}>↺ Turn left</button><button onClick={()=>send(0,0,0)}>■ Stop</button><button onClick={()=>send(0,0,-.3)}>Turn right ↻</button><button onClick={()=>send(-.15,0,0)}>▼ Backward</button></div></Card></>}

function Motions({t,poses,actions,refresh,log,preview,onPreview}:{t:Telemetry;poses:Pose[];actions:MotionAction[];refresh:()=>Promise<void>;log:(s:string)=>void;preview?:JointCommand[];onPreview:(j?:JointCommand[])=>void}){const [mode,setMode]=useState<'pose'|'action'>('pose');return <><MujocoLauncher telemetry={t} previewJoints={preview}/><div className="subtabs"><button className={mode==='pose'?'active':''} onClick={()=>setMode('pose')}>Pose Library / Editor</button><button className={mode==='action'?'active':''} onClick={()=>setMode('action')}>Action Library / Editor</button></div>{mode==='pose'?<PoseEditor t={t} poses={poses} refresh={refresh} log={log} onPreview={onPreview}/>:<ActionEditor poses={poses} actions={actions} refresh={refresh} log={log} onPreview={onPreview}/>}</>}

function PoseEditor({t,poses,refresh,log,onPreview}:{t:Telemetry;poses:Pose[];refresh:()=>Promise<void>;log:(s:string)=>void;onPreview:(j?:JointCommand[])=>void}){
  const [id,setId]=useState<number|undefined>(poses[0]?.id);const source=poses.find(p=>p.id===id)??poses[0];const [draft,setDraft]=useState<Pose|undefined>();
  useEffect(()=>setDraft(source?structuredClone(source):undefined),[source?.id,poses]);
  const updateJoint=(i:number,key:keyof JointCommand,value:number|null)=>{if(!draft)return;const x=structuredClone(draft);(x.joints[i] as any)[key]=value;setDraft(x)};
  const capture=()=>{if(!draft)return;const measured=new Map(t.joints.map(j=>[j.name,j.q]));setDraft({...draft,joints:draft.joints.map(j=>({...j,position:measured.get(j.joint_name)??j.position}))});log('Captured current measured joint state into pose draft')};
  const create=async()=>{try{const created=await api.createPose({name:`custom_pose_${Date.now()}`,description:'',category:'custom',default_duration:.4,version:1,joints:t.joints.map(j=>({joint_name:j.name,position:j.q,velocity:null,kp:null,kd:null,tau_ff:0}))});await refresh();setId(created.id);log(`Created pose ${created.name}`)}catch{log('New pose creation failed')}};
  return <div className="editor-layout"><Card title="Pose Library"><button className="button primary" onClick={create}>+ New Pose</button><div className="library topgap-sm">{poses.map(p=><button className={p.id===source?.id?'selected':''} key={p.id} onClick={()=>setId(p.id)}><b>{p.name}</b><span>{p.category} · v{p.version}</span></button>)}</div></Card><Card title="Pose Editor">{draft&&<><div className="form3"><label>Name<input value={draft.name} onChange={e=>setDraft({...draft,name:e.target.value})}/></label><label>Duration<input type="number" step=".05" value={draft.default_duration} onChange={e=>setDraft({...draft,default_duration:+e.target.value})}/></label><label>Category<input value={draft.category} onChange={e=>setDraft({...draft,category:e.target.value})}/></label></div><div className="actions"><button className="button" onClick={capture}>Capture Current Robot Pose</button><button className="button" onClick={()=>onPreview(draft.joints)}>Preview in MuJoCo</button><button className="button" onClick={()=>onPreview(undefined)}>Mirror Measured State</button><button className="button primary" onClick={async()=>{try{const saved=await api.updatePose(draft.id,draft);setDraft(saved);log(`Saved pose ${draft.name}`);await refresh()}catch{log('Pose save failed')}}}>Save Pose</button></div><div className="table-wrap"><table><thead><tr><th>Joint</th><th>q_des</th><th>Kp override</th><th>Kd override</th><th>tau_ff</th></tr></thead><tbody>{draft.joints.map((j,i)=><tr key={j.joint_name}><td>{j.joint_name}</td><td><input type="number" step=".01" value={j.position} onChange={e=>updateJoint(i,'position',+e.target.value)}/></td><td><input type="number" step="1" placeholder="default" value={j.kp??''} onChange={e=>updateJoint(i,'kp',e.target.value===''?null:+e.target.value)}/></td><td><input type="number" step=".1" placeholder="default" value={j.kd??''} onChange={e=>updateJoint(i,'kd',e.target.value===''?null:+e.target.value)}/></td><td><input type="number" step=".1" value={j.tau_ff??0} onChange={e=>updateJoint(i,'tau_ff',+e.target.value)}/></td></tr>)}</tbody></table></div></>}</Card></div>}

function ActionEditor({poses,actions,refresh,log,onPreview}:{poses:Pose[];actions:MotionAction[];refresh:()=>Promise<void>;log:(s:string)=>void;onPreview:(j?:JointCommand[])=>void}){
  const [id,setId]=useState<number|undefined>(actions[0]?.id);const source=actions.find(a=>a.id===id)??actions[0];const [draft,setDraft]=useState<MotionAction|undefined>();useEffect(()=>setDraft(source?structuredClone(source):undefined),[source?.id,actions]);const poseName=(pid:number)=>poses.find(p=>p.id===pid)?.name??`pose ${pid}`;
  const normalize=(steps:ActionStep[])=>steps.map((x,i)=>({...x,sequence:i+1}));
  const patchStep=(i:number,patch:Partial<ActionStep>)=>{if(!draft)return;const steps=structuredClone(draft.steps);steps[i]={...steps[i],...patch};setDraft({...draft,steps:normalize(steps)})};
  const move=(i:number,delta:number)=>{if(!draft)return;const j=i+delta;if(j<0||j>=draft.steps.length)return;const steps=structuredClone(draft.steps);[steps[i],steps[j]]=[steps[j],steps[i]];setDraft({...draft,steps:normalize(steps)})};
  const create=async()=>{try{const created=await api.createAction({name:`custom_action_${Date.now()}`,description:'',category:'custom',action_type:'sequence',loopable:false,version:1,steps:[]});await refresh();setId(created.id);log(`Created action ${created.name}`)}catch{log('New action creation failed')}};
  return <div className="editor-layout"><Card title="Action Library"><button className="button primary" onClick={create}>+ New Action</button><div className="library topgap-sm">{actions.map(a=><button key={a.id} className={a.id===source?.id?'selected':''} onClick={()=>setId(a.id)}><b>{a.name}</b><span>{a.steps.length} steps · v{a.version}</span></button>)}</div></Card><Card title="Action Editor">{draft&&<><div className="form3"><label>Name<input value={draft.name} onChange={e=>setDraft({...draft,name:e.target.value})}/></label><label>Type<input value={draft.action_type} onChange={e=>setDraft({...draft,action_type:e.target.value})}/></label><label>Category<input value={draft.category} onChange={e=>setDraft({...draft,category:e.target.value})}/></label></div><label className="checkline"><input type="checkbox" checked={draft.loopable} onChange={e=>setDraft({...draft,loopable:e.target.checked})}/> Loopable action</label><div className="timeline">{draft.steps.map((s,i)=><div key={`${s.sequence}-${i}`}><b>{i+1}</b><span>{poseName(s.pose_id)}</span><small>{s.duration.toFixed(2)}s · {s.interpolation}</small></div>)}</div><div className="table-wrap"><table><thead><tr><th>#</th><th>Pose</th><th>Duration</th><th>Interpolation</th><th>Support</th><th>Order</th></tr></thead><tbody>{draft.steps.map((s,i)=><tr key={i}><td>{i+1}</td><td><select value={s.pose_id} onChange={e=>{const pid=+e.target.value;const pose=poses.find(p=>p.id===pid);patchStep(i,{pose_id:pid,duration:pose?.default_duration??s.duration})}}>{poses.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></td><td><input type="number" min=".05" step=".05" value={s.duration} onChange={e=>patchStep(i,{duration:+e.target.value})}/></td><td><select value={s.interpolation} onChange={e=>patchStep(i,{interpolation:e.target.value as ActionStep['interpolation']})}><option>linear</option><option>cubic</option><option>quintic</option><option>minimum_jerk</option></select></td><td><select value={s.support_state??'DOUBLE'} onChange={e=>patchStep(i,{support_state:e.target.value})}><option>DOUBLE</option><option>LEFT</option><option>RIGHT</option><option>FLIGHT</option></select></td><td><div className="row-actions"><button onClick={()=>move(i,-1)}>↑</button><button onClick={()=>move(i,1)}>↓</button><button onClick={()=>setDraft({...draft,steps:normalize(draft.steps.filter((_,k)=>k!==i))})}>×</button></div></td></tr>)}</tbody></table></div><div className="actions"><button className="button" onClick={()=>{const pose=poses[0];if(!pose)return;const step:ActionStep={sequence:draft.steps.length+1,pose_id:pose.id,duration:pose.default_duration,interpolation:'cubic',support_state:'DOUBLE'};setDraft({...draft,steps:[...draft.steps,step]})}}>+ Add Pose Step</button><button className="button" onClick={async()=>{try{const r=await api.validateAction(draft.id);log(r.valid?'Action validation PASS':`Action validation FAIL: ${r.errors.join(', ')}`)}catch{log('Validation failed')}}}>Validate</button><button className="button" onClick={async()=>{try{onPreview(undefined);const r=await api.runAction(draft.id);log(r.message)}catch{log('Simulation preview failed')}}}>Run Sim Preview</button><button className="button primary" onClick={async()=>{try{const saved=await api.updateAction(draft.id,draft);setDraft(saved);log(`Saved action ${draft.name}`);await refresh()}catch{log('Action save failed')}}}>Save Action</button></div></>}</Card></div>}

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
