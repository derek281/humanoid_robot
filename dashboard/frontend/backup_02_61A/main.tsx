import { WalkingRosControlPanel } from "./components/WalkingRosControlPanel";
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';
import { RealSenseRgbPanel } from "./components/RealSenseRgbPanel";

createRoot(document.getElementById('root')!).render(
  <StrictMode><>
        <App />
        <WalkingRosControlPanel />
      </></StrictMode>,
);


const realsenseRgbHost =
  document.createElement("div");

realsenseRgbHost.id =
  "realsense-rgb-root";

document.body.appendChild(
  realsenseRgbHost,
);

createRoot(
  realsenseRgbHost,
).render(
  <RealSenseRgbPanel />,
);
