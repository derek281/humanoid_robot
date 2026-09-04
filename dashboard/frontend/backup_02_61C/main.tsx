import { WalkingRosControlPanel } from "./components/WalkingRosControlPanel";
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';
import "./dashboardUnifiedTheme.css";

createRoot(document.getElementById('root')!).render(
  <StrictMode><>
        <App />
        <WalkingRosControlPanel />
      </></StrictMode>,
);



