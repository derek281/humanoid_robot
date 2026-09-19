#!/bin/bash


source /opt/ros/humble/setup.bash

source install/setup.bash


echo
echo "================================================"
echo " LAYER 05-06.13 BALANCE QUALIFICATION"
echo "================================================"


echo
echo "===== CONTROLLERS ====="

ros2 control list_controllers



echo
echo "===== JOINT INTERFACES ====="

ros2 control list_hardware_interfaces | \
grep position



echo
echo "===== BALANCE NODE ====="

ros2 node list | \
grep balance



echo
echo "===== STATE TOPICS ====="

ros2 topic list | \
grep humanoid/state



echo
echo "================================================"

echo "QUALIFICATION CHECK COMPLETE"

echo "================================================"

