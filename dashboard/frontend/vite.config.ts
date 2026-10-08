import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    // Same port as FASTAPI_PORT in runtime/windevpc.sh (:8000 is the Booster T2 dashboard).
    proxy: {
      '/api': 'http://127.0.0.1:8002',
      '/ws': { target: 'ws://127.0.0.1:8002', ws: true },
    },
  },
  optimizeDeps: { exclude: ['@mujoco/mujoco'] },
});
