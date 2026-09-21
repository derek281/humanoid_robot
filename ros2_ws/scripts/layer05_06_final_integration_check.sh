#!/bin/bash


source /opt/ros/humble/setup.bash

source install/setup.bash


echo
echo "================================================"
echo " LAYER 05-06.15 FINAL BALANCE INTEGRATION TEST"
echo "================================================"



echo
echo "===== CONTROLLERS ====="

ros2 control list_controllers



echo
echo "===== POSITION COMMAND COUNT ====="

ros2 control list_hardware_interfaces | \
grep "/position \[available\]"



echo
echo "===== BALANCE TOPICS ====="

ros2 topic list | \
grep "/humanoid/control/balance"



echo
echo "===== STATE TOPICS ====="

ros2 topic list | \
grep "/humanoid/state"



echo
echo "===== NODE CHECK ====="

ros2 node list | \
grep -E "balance|controller"



echo
echo "================================================"

echo "LAYER 05-06.15 COMPLETE"

echo "================================================"

