#!/bin/bash


echo
echo "============================================================"
echo " LAYER 05-07.14 MUJOCO VALIDATION"
echo "============================================================"


echo
echo "===== NODE CHECK ====="

ros2 node list | \
grep humanoid_wbpc_controller_node \
&& echo "WBPC NODE: PASS" \
|| echo "WBPC NODE: FAIL"



echo
echo "===== JOINT STATE ====="

timeout 5 ros2 topic echo \
/joint_states \
sensor_msgs/msg/JointState \
--once \
&& echo "JOINT STATE: PASS" \
|| echo "JOINT STATE: FAIL"



echo
echo "===== WBPC OUTPUT TOPIC ====="

ros2 topic list | \
grep wbpc/reference \
&& echo "WBPC OUTPUT TOPIC: PASS" \
|| echo "WBPC OUTPUT TOPIC: FAIL"



echo
echo "============================================================"
echo " LAYER 05-07.14 VALIDATION COMPLETE"
echo "============================================================"
