#!/bin/bash


echo
echo "============================================================"
echo " LAYER 05-07.15.08 ENCOS LIVE COMMAND PATH VALIDATION"
echo "============================================================"


echo
echo "===== WBPC OUTPUT ====="

ros2 topic info \
/humanoid/control/wbpc/reference


echo
echo "===== CONTROLLERS ====="

ros2 control list_controllers


echo
echo "===== COMMAND INTERFACES ====="

ros2 control list_hardware_interfaces | \
grep "command interfaces"


echo
echo "===== ENCOS NODE ====="

ros2 node list | \
grep encos


echo
echo "============================================================"
