import './calibrationActualPositionMode';
import './calibrationMotorAlignment';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import "./styles/tokens.css";
import './styles/core/styles.css';
import "./styles/core/dashboardUnifiedTheme.css";
import "./styles/layer09Harmonic.css";
import "./styles/pages/overviewHarmonyRestore.css";
import "./dashboardModern.css";
import "./dashboardPremium.css";

createRoot(document.getElementById('root')!).render(
  <StrictMode><>
        <App />
</></StrictMode>,
);



