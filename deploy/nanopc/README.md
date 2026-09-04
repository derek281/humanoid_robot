# NanoPC deployment

The service example intentionally uses `Nice=10` so the dashboard runs below control-critical software. Change user/path for the real installation.

Recommended order:
1. Build frontend on a development machine or NanoPC.
2. Create backend virtualenv and install requirements.
3. Copy the monorepo to `/opt/humanoid_robot` or adjust the service path.
4. Install the systemd service.
5. Benchmark ros2_control jitter with the dashboard idle and under active browser use before production use.
