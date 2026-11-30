#!/bin/bash


echo
echo "============================================================"
echo " LAYER 05-07.15.09 BUMPLESS TRANSFER VALIDATION"
echo "============================================================"


echo

echo "===== HEADER ====="


test -f \
src/humanoid_wbpc_controller/include/humanoid_wbpc_controller/wbpc_bumpless_transfer.hpp \
&& echo "HEADER: PASS" \
|| echo "HEADER: FAIL"



echo

echo "===== SOURCE ====="


test -f \
src/humanoid_wbpc_controller/src/wbpc_bumpless_transfer.cpp \
&& echo "SOURCE: PASS" \
|| echo "SOURCE: FAIL"



echo

echo "===== JOINT STATE ====="


ros2 topic echo \
/joint_states \
sensor_msgs/msg/JointState \
--once | grep "position"



echo

echo "===== WBPC OUTPUT ====="


ros2 topic echo \
/humanoid/control/wbpc/reference \
trajectory_msgs/msg/JointTrajectory \
--once | grep -A5 positions



echo

echo "============================================================"
