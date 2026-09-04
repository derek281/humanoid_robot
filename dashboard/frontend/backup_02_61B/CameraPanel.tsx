export default function CameraPanel({ kind, fps }:{ kind:'RGB'|'DEPTH'; fps:number }) {
  const url = kind === 'RGB' ? import.meta.env.VITE_RGB_STREAM_URL : import.meta.env.VITE_DEPTH_STREAM_URL;
  return <section className="card camera-card">
    <div className="section-title"><div><h3>{kind} Camera</h3><p>{kind === 'RGB' ? '/camera/color/image_raw' : '/camera/depth/image_raw'}</p></div><span className="status-pill">{fps.toFixed(1)} FPS</span></div>
    <div className={`camera-frame ${kind.toLowerCase()}`}>
      {url ? <img src={url} alt={`${kind} camera stream`} /> : <div className="camera-placeholder"><strong>{kind}</strong><span>Configure VITE_{kind}_STREAM_URL for Jetson stream</span></div>}
    </div>
  </section>;
}
