Humanoid 5-Minute Microphone ROS 2 Bag
=======================================

Topic:
  /microphone_array/audio/asr

Message type:
  humanoid_audio_msgs/msg/AudioFrame

Audio contract:
  sample_rate: 16000
  channels: 1
  samples_per_channel: 320
  encoding: S16_LE
  data: 640 bytes per message
  publish rate during playback: 50 Hz
  messages: 15000
  source duration: 300.000 seconds

Required before playback:
  The humanoid_audio_msgs package must be built and sourced.

Example:
  source /opt/ros/humble/setup.bash
  source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash

  ros2 bag info humanoid_5min_microphone_bag
  ros2 bag play humanoid_5min_microphone_bag

Checks in another terminal:
  source /opt/ros/humble/setup.bash
  source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash

  ros2 topic hz /microphone_array/audio/asr
  ros2 topic echo /microphone_array/audio/asr --once

Loop playback:
  ros2 bag play humanoid_5min_microphone_bag --loop

Notes:
  - This bag uses ROS 2 Humble-compatible SQLite3 rosbag2 layout.
  - The final audio frame is zero-padded only if the WAV length is not an exact
    multiple of 320 samples. This source is exactly 300 seconds.
  - Header frame_id is microphone_array_link.
