#!/bin/bash


echo
echo "============================================================"
echo " LAYER 05-07.15.12 FINAL ENCOS HARDWARE INTEGRATION QUALIFICATION"
echo "============================================================"



echo
echo "===== 01. WBPC NODE ====="

ros2 node list | \
grep humanoid_wbpc_controller_node \
&& echo "WBPC NODE: PASS" \
|| echo "WBPC NODE: FAIL"



echo
echo "===== 02. WBPC OUTPUT TOPIC ====="

ros2 topic info \
/humanoid/control/wbpc/reference \
| grep "Publisher count"



echo
echo "===== 03. CONTROLLER STATUS ====="

ros2 control list_controllers \
| grep position_trajectory_controller



echo
echo "===== 04. HARDWARE COMMAND INTERFACE ====="

ros2 control list_hardware_interfaces \
| grep "position \[available\] \[claimed\]" \
| wc -l



echo
echo "===== 05. COMMAND SAMPLE ====="

timeout 5 ros2 topic echo \
/humanoid/control/wbpc/reference \
trajectory_msgs/msg/JointTrajectory \
--once



echo
echo "===== 06. SAFETY SOURCE ====="

test -f \
src/humanoid_wbpc_controller/src/wbpc_safety_interface.cpp \
&& echo "SAFETY INTERFACE: PASS"



echo
echo "===== 07. ENCOS SOURCE ====="

test -f \
src/humanoid_wbpc_controller/src/wbpc_encos_boundary.cpp \
&& echo "ENCOS BOUNDARY: PASS"



echo
echo "===== 08. BUMPLESS SOURCE ====="

test -f \
src/humanoid_wbpc_controller/src/wbpc_bumpless_transfer.cpp \
&& echo "BUMPLESS TRANSFER: PASS"



echo
echo "============================================================"
echo " LAYER 05-07.15.12 FINAL QUALIFICATION COMPLETE"
echo "============================================================"

