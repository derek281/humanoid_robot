ros2 run image_view image_view \
  --ros-args \
  -r image:=/camera/camera/color/image_raw \
  -p image_transport:=raw


### 

cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0