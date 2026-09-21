#!/bin/bash


echo
echo "============================================================"
echo " LAYER 05-07.16 FINAL WBPC QUALIFICATION"
echo "============================================================"



echo
echo "===== 01. PACKAGE ====="

ros2 pkg prefix \
humanoid_wbpc_controller



echo
echo "===== 02. EXECUTABLES ====="

ros2 pkg executables \
humanoid_wbpc_controller



echo
echo "===== 03. WBPC NODE ====="

ros2 node list | \
grep humanoid_wbpc_controller_node \
&& echo "WBPC NODE: PASS"



echo
echo "===== 04. WBPC OUTPUT ====="

ros2 topic info \
/humanoid/control/wbpc/reference



echo
echo "===== 05. CONTROLLER ====="

ros2 control list_controllers



echo
echo "===== 06. COMMAND INTERFACE COUNT ====="

ros2 control list_hardware_interfaces \
| grep "position \[available\] \[claimed\]" \
| wc -l



echo
echo "===== 07. JOINT COMMAND SAMPLE ====="

timeout 5 ros2 topic echo \
/humanoid/control/wbpc/reference \
trajectory_msgs/msg/JointTrajectory \
--once



echo
echo "===== 08. SOURCE QUALIFICATION ====="


FILES="
wbpc_state_manager.cpp
wbpc_task_manager.cpp
wbpc_posture_task.cpp
wbpc_com_task.cpp
wbpc_foot_pose_task.cpp
wbpc_joint_limit_task.cpp
wbpc_balance_task.cpp
wbpc_null_space.cpp
wbpc_position_reference.cpp
wbpc_jtc_interface.cpp
wbpc_joint_state_adapter.cpp
wbpc_safety_interface.cpp
wbpc_encos_boundary.cpp
wbpc_bumpless_transfer.cpp
wbpc_joint_command_validator.cpp
"


for file in $FILES
do

 if test -f \
 src/humanoid_wbpc_controller/src/$file

 then
   echo "$file : PASS"

 else
   echo "$file : FAIL"

 fi

done



echo
echo "===== 09. CONFIGURATION ====="

test -f \
src/humanoid_wbpc_controller/config/wbpc.yaml \
&& echo "WBPC CONFIG: PASS"


test -f \
src/humanoid_wbpc_controller/config/wbpc_parameters.yaml \
&& echo "PARAMETER CONFIG: PASS"



echo
echo "============================================================"
echo " LAYER 05-07.16 FINAL QUALIFICATION COMPLETE"
echo "============================================================"

