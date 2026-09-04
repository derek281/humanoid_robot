import { useEffect, useRef, useState } from 'react';
import { HumanoidMujocoRuntime } from '../mujoco/HumanoidMujocoRuntime';
import type { JointCommand, Telemetry } from '../types';

export default function MujocoViewer({ telemetry, previewJoints }:{ telemetry: Telemetry; previewJoints?: JointCommand[] }) {
  const host = useRef<HTMLDivElement>(null);
  const runtime = useRef<HumanoidMujocoRuntime | null>(null);
  const [status, setStatus] = useState('Loading MuJoCo WASM…');
  const modelUrl = (import.meta.env.VITE_MUJOCO_MODEL_URL as string | undefined) ?? '/mujoco/asimo/xmls/asimov_integration.xml';

  useEffect(() => {
    if (!host.current) return;
    const instance = new HumanoidMujocoRuntime(host.current);
    runtime.current = instance;
    let cancelled = false;
    fetch(modelUrl)
      .then(r => { if (!r.ok) throw new Error(`MJCF ${r.status}`); return r.text(); })
      .then(xml => instance.initialize(xml))
      .then(() => { if (!cancelled) setStatus('MuJoCo mirror ready'); })
      .catch(err => { if (!cancelled) setStatus(`MuJoCo unavailable: ${String(err)}`); });
    return () => { cancelled = true; instance.dispose(); runtime.current = null; };
  }, [modelUrl]);

  useEffect(() => {
    if (!runtime.current) return;
    if (previewJoints?.length) {
      runtime.current.applyTargetPose(Object.fromEntries(previewJoints.map(j => [j.joint_name, j.position])));
    } else {
      runtime.current.resetMirrorMode();
      runtime.current.applyMirrorState(telemetry.base, telemetry.joints);
    }
  }, [telemetry, previewJoints]);

  return <section className="card mujoco-card">
    <div className="section-title"><div><h3>MuJoCo Robot State</h3><p>{previewJoints?.length ? 'POSE PREVIEW' : 'REAL / MIRROR MODE'} · browser-side WASM</p></div><span className="status-pill">{status}</span></div>
    <div ref={host} className="mujoco-host" aria-label="Interactive MuJoCo humanoid robot viewer" />
    <div className="viewer-footer"><span>Measured joints: {telemetry.joints.length}</span><span>Base z: {telemetry.base.position[2].toFixed(3)} m</span><span>Drag: orbit · Wheel: zoom</span></div>
  </section>;
}
