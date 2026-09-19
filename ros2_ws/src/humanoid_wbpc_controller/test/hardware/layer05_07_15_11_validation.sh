#!/bin/bash


echo
echo "============================================================"
echo " LAYER 05-07.15.11 ENCOS COMMAND STREAM MONITOR"
echo "============================================================"


echo

echo "===== WBPC TOPIC ====="

ros2 topic info \
/humanoid/control/wbpc/reference


echo

echo "===== JTC STATUS ====="

ros2 control list_controllers


echo

echo "===== HARDWARE CLAIM ====="

ros2 control list_hardware_interfaces | \
grep position


echo

echo "===== COMMAND SAMPLE ====="

timeout 5 ros2 topic echo \
/humanoid/control/wbpc/reference \
trajectory_msgs/msg/JointTrajectory \
--once


echo

echo "============================================================"
echo " LAYER 05-07.15.11 VALIDATION COMPLETE"
echo "============================================================"

