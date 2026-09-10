Humanoid Dashboard Speaker Control — Settings Tab

Adds:
- Live speaker status
- Volume / Gain slider
- Mute / Unmute
- Stop Playback
- Backend/device/status
- PCM format
- frame counters

Uses the validated real Layer 02-07 ROS 2 interface:
  /speaker/state
  /speaker/set_gain
  /speaker/set_mute
  /speaker/stop

Apply:
  unzip humanoid_dashboard_speaker_settings_patch.zip
  cd humanoid_dashboard_speaker_settings_patch
  python3 apply_speaker_settings_patch.py

Then verify the existing backend main.py still includes speaker_api:
  grep -nE 'speaker_api|speaker_router|include_router' \
    ~/robot_project/humanoid_robot/dashboard/backend/app/main.py

Backend API:
  GET  /api/speaker/state
  POST /api/speaker/gain   {"gain":0.7}
  POST /api/speaker/mute   {"mute":true}
  POST /api/speaker/stop

Defaults:
  ROS_DOMAIN_ID=20
  ROS_LOCALHOST_ONLY=0

Optional env override:
  HUMANOID_ROS_DOMAIN_ID
