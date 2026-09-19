#include <iostream>
#include <set>
#include <string>

#include "encos_driver/full_23_joint_virtual_calibration.hpp"

using encos_driver::calibration::
  CalibrationState;

using encos_driver::calibration::
  Full23JointVirtualCalibration;

using encos_driver::calibration::
  ValidationState;

using encos_driver::calibration::
  VerificationState;

namespace
{

int failures = 0;

void check(
  bool condition,
  const std::string & message)
{
  if (condition)
  {
    std::cout
      << "PASS: "
      << message
      << '\n';
  }
  else
  {
    std::cout
      << "FAIL: "
      << message
      << '\n';

    ++failures;
  }
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.32 — PURE FULL 23-JOINT VIRTUAL TEST\n"
    << "============================================================\n";


  const auto & topology =
    Full23JointVirtualCalibration::
      topology();


  check(
    topology.size() == 23U,
    "topology contains 23 motors");


  std::size_t can0_count =
    0U;

  std::size_t can1_count =
    0U;

  std::set<std::string>
    joints;

  std::set<std::string>
    addresses;


  for (const auto & entry : topology)
  {
    joints.insert(
      entry.joint_name);

    addresses.insert(
      std::string(
        entry.bus_name) +
      ":" +
      std::to_string(
        entry.motor_id));


    if (
      std::string(
        entry.bus_name) ==
        "virtual_can0")
    {
      ++can0_count;
    }
    else if (
      std::string(
        entry.bus_name) ==
        "virtual_can1")
    {
      ++can1_count;
    }
  }


  check(
    joints.size() == 23U,
    "23 unique logical joints");


  check(
    addresses.size() == 23U,
    "23 unique virtual motor addresses");


  check(
    can0_count == 12U,
    "virtual_can0 motor count = 12");


  check(
    can1_count == 11U,
    "virtual_can1 motor count = 11");


  check(
    joints.count(
      "left_wrist_yaw_joint") == 0U,
    "left wrist yaw excluded");


  check(
    joints.count(
      "right_wrist_yaw_joint") == 0U,
    "right wrist yaw excluded");


  Full23JointVirtualCalibration
    sweep;


  const auto summary =
    sweep.run();


  check(
    summary.accepted,
    "full 23-joint virtual sweep accepted");


  check(
    summary.operation_count ==
      161U,
    "161 calibration operations executed");


  check(
    summary.mapped_joint_count ==
      23U,
    "mapped count = 23");


  check(
    summary.direction_calibrated_joint_count ==
      23U,
    "direction calibrated count = 23");


  check(
    summary.zero_calibrated_joint_count ==
      23U,
    "zero calibrated count = 23");


  check(
    summary.min_limit_calibrated_joint_count ==
      23U,
    "minimum limit count = 23");


  check(
    summary.max_limit_calibrated_joint_count ==
      23U,
    "maximum limit count = 23");


  check(
    summary.validated_joint_count ==
      23U,
    "validated count = 23");


  check(
    summary.verified_joint_count ==
      23U,
    "VERIFIED count = 23");


  check(
    summary.virtual_verified_joint_count ==
      23U,
    "VIRTUAL_VERIFIED count = 23");


  check(
    summary.hardware_verified_joint_count ==
      0U,
    "hardware verified count = 0");


  check(
    summary.error_joint_count ==
      0U,
    "error joint count = 0");


  for (const auto & entry : topology)
  {
    const auto * record =
      sweep.workflow().record(
        entry.joint_name);


    check(
      record != nullptr,
      std::string(
        entry.joint_name) +
        " record exists");


    if (record == nullptr)
    {
      continue;
    }


    check(
      record->calibration_state ==
        CalibrationState::VERIFIED,
      std::string(
        entry.joint_name) +
        " state=VERIFIED");


    check(
      record->validation_state ==
        ValidationState::VALID,
      std::string(
        entry.joint_name) +
        " validation=VALID");


    check(
      record->verification_state ==
        VerificationState::VIRTUAL_VERIFIED,
      std::string(
        entry.joint_name) +
        " verification=VIRTUAL_VERIFIED");


    check(
      !Full23JointVirtualCalibration::
        is_state_only_wrist(
          entry.joint_name),
      std::string(
        entry.joint_name) +
        " is command joint");
  }


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.32 PURE FULL 23-JOINT VIRTUAL CALIBRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.32 PURE FULL 23-JOINT VIRTUAL CALIBRATION: PASS\n"
    << "============================================================\n";

  return 0;
}
