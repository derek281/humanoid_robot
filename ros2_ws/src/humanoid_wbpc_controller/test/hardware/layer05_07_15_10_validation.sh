#!/bin/bash


echo
echo "============================================================"
echo " LAYER 05-07.15.10 ENCOS 23 JOINT COMMAND VALIDATION"
echo "============================================================"


echo

echo "===== SOURCE ====="

grep -n \
"expected_joint_names_" \
src/humanoid_wbpc_controller/src/wbpc_joint_command_validator.cpp


echo

echo "===== JOINT COUNT ====="

grep -n \
"!=23" \
src/humanoid_wbpc_controller/src/wbpc_joint_command_validator.cpp


echo

echo "===== FINITE CHECK ====="

grep -n \
"isfinite" \
src/humanoid_wbpc_controller/src/wbpc_joint_command_validator.cpp


echo

echo "============================================================"
