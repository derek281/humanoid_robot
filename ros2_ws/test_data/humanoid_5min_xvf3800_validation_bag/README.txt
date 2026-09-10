Humanoid XVF3800 ROS 2 Validation Bag
======================================

Topics:
  /microphone_array/audio/asr  humanoid_audio_msgs/msg/AudioFrame
  /microphone_array/audio/raw  humanoid_audio_msgs/msg/AudioFrame
  /microphone_array/doa        humanoid_audio_msgs/msg/DirectionOfArrival
  /microphone_array/vad        std_msgs/msg/Bool

Audio:
  16000 Hz, S16_LE, 320 samples/channel, 50 Hz
  ASR: 1 channel
  RAW: 4 synthetic channels (mono duplicated to all four)

Purpose:
  Software validation of Jetson/WinDev bringup, ROS 2 DDS transport,
  and dashboard microphone snapshot integration.

This does NOT validate physical XVF3800 beamforming/DoA acoustics.

Playback:
  source /opt/ros/humble/setup.bash
  source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash
  export ROS_DOMAIN_ID=20
  export ROS_LOCALHOST_ONLY=0
  ros2 bag play humanoid_5min_xvf3800_validation_bag --loop
