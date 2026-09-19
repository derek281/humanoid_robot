#include <cmath>
#include <iostream>
#include <set>
#include <string>

#include "encos_driver/virtual_encos_motor.hpp"
#include "encos_driver/virtual_encos_motor_bank.hpp"

using encos_driver::virtual_backend::VirtualEncosMotorBank;
using encos_driver::virtual_backend::VirtualMotorFault;

namespace
{

int failures = 0;


void check(
  bool condition,
  const std::string & message)
{
  if (condition) {
    std::cout
      << "PASS: "
      << message
      << '\n';
  } else {
    std::cout
      << "FAIL: "
      << message
      << '\n';

    ++failures;
  }
}


bool close_enough(
  double left,
  double right,
  double tolerance = 1.0e-9)
{
  return
    std::abs(
      left -
      right) <=
    tolerance;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.06 — VIRTUAL ENCOS MOTOR BACKEND TEST\n"
    << "============================================================\n";


  auto bank =
    VirtualEncosMotorBank::
      from_generated_manifest(
        1.0,
        0.0);


  check(
    bank.size() == 23,
    "exactly 23 virtual ENCOS motors created");


  check(
    bank.connected_count() == 23,
    "all 23 virtual motors initially connected");


  const auto snapshots =
    bank.snapshots();


  std::set<std::string>
    joint_names;

  std::set<std::string>
    addresses;


  for (
    const auto & snapshot :
    snapshots)
  {
    joint_names.insert(
      snapshot.joint_name);

    addresses.insert(
      snapshot.bus_name +
      ":" +
      std::to_string(
        snapshot.motor_id));

    check(
      close_enough(
        snapshot.position_rad,
        0.0),
      snapshot.joint_name +
      " initial position is zero");

    check(
      close_enough(
        snapshot.velocity_rad_s,
        0.0),
      snapshot.joint_name +
      " initial velocity is zero");

    check(
      snapshot.fault ==
        VirtualMotorFault::NONE,
      snapshot.joint_name +
      " initial fault is NONE");
  }


  check(
    joint_names.size() == 23,
    "23 unique virtual joint names");


  check(
    addresses.size() == 23,
    "23 unique virtual motor addresses");


  auto * left_hip =
    bank.find_by_joint(
      "left_hip_pitch_joint");


  check(
    left_hip != nullptr,
    "lookup by joint name works");


  if (
    left_hip != nullptr)
  {
    check(
      left_hip->bus_name() ==
        "virtual_can0",
      "left hip bus identity correct");

    check(
      left_hip->motor_id() ==
        4,
      "left hip motor ID correct");


    check(
      left_hip->command_position(
        1.0),
      "position command accepted");


    left_hip->update(
      0.25);


    check(
      close_enough(
        left_hip->true_position_rad(),
        0.25),
      "velocity-limited motion step 1");


    left_hip->update(
      0.25);


    check(
      close_enough(
        left_hip->true_position_rad(),
        0.50),
      "velocity-limited motion step 2");


    left_hip->update(
      0.50);


    check(
      close_enough(
        left_hip->true_position_rad(),
        1.0),
      "motor reaches commanded target");
  }


  auto * delayed =
    bank.find_by_joint(
      "left_knee_joint");


  check(
    delayed != nullptr,
    "delayed-motor lookup works");


  if (
    delayed != nullptr)
  {
    delayed->force_position(
      0.0);

    check(
      delayed->set_response_delay_sec(
        0.20),
      "response delay configured");


    check(
      delayed->command_position(
        0.5),
      "delayed position command accepted");


    delayed->update(
      0.10);


    check(
      close_enough(
        delayed->true_position_rad(),
        0.0),
      "motor holds during response delay");


    delayed->update(
      0.10);


    check(
      delayed->true_position_rad() >
        0.0,
      "motor begins moving after response delay");
  }


  auto * disconnected =
    bank.find_by_joint(
      "right_knee_joint");


  check(
    disconnected != nullptr,
    "disconnect-test motor found");


  if (
    disconnected != nullptr)
  {
    disconnected->set_fault(
      VirtualMotorFault::DISCONNECTED);


    check(
      !disconnected->connected(),
      "DISCONNECTED fault changes connection state");


    check(
      !disconnected->command_position(
        0.5),
      "command rejected while disconnected");


    check(
      disconnected->rejected_command_count() ==
        1,
      "rejected command counter increments");


    disconnected->clear_fault();


    check(
      disconnected->connected(),
      "clear fault restores connection");
  }


  auto * stuck =
    bank.find_by_joint(
      "right_hip_pitch_joint");


  check(
    stuck != nullptr,
    "stuck-test motor found");


  if (
    stuck != nullptr)
  {
    stuck->force_position(
      0.0);

    stuck->set_fault(
      VirtualMotorFault::STUCK);


    check(
      stuck->command_position(
        1.0),
      "STUCK motor still accepts command");


    stuck->update(
      1.0);


    check(
      close_enough(
        stuck->true_position_rad(),
        0.0),
      "STUCK motor position does not move");


    stuck->clear_fault();

    stuck->update(
      1.0);


    check(
      stuck->true_position_rad() >
        0.0,
      "motor resumes after STUCK fault cleared");
  }


  auto * invalid_encoder =
    bank.find_by_joint(
      "neck_yaw_joint");


  check(
    invalid_encoder != nullptr,
    "encoder-fault motor found");


  if (
    invalid_encoder != nullptr)
  {
    invalid_encoder->set_fault(
      VirtualMotorFault::ENCODER_INVALID);


    check(
      std::isnan(
        invalid_encoder->
          measured_position_rad()),
      "ENCODER_INVALID returns NaN measurement");


    invalid_encoder->clear_fault();


    check(
      std::isfinite(
        invalid_encoder->
          measured_position_rad()),
      "encoder measurement recovers");
  }


  auto * disabled =
    bank.find_by_joint(
      "right_elbow_joint");


  check(
    disabled != nullptr,
    "disabled-test motor found");


  if (
    disabled != nullptr)
  {
    disabled->set_enabled(
      false);


    check(
      !disabled->command_position(
        0.4),
      "disabled motor rejects position command");


    disabled->set_enabled(
      true);


    check(
      disabled->command_position(
        0.4),
      "re-enabled motor accepts command");
  }


  auto * by_address =
    bank.find_by_address(
      "virtual_can1",
      11);


  check(
    by_address != nullptr,
    "lookup by virtual CAN address works");


  if (
    by_address != nullptr)
  {
    check(
      by_address->joint_name() ==
        "waist_yaw_joint",
      "virtual_can1:11 maps to waist_yaw_joint");
  }


  check(
    bank.find_by_joint(
      "left_wrist_yaw_joint") ==
      nullptr,
    "left state-only wrist has no virtual motor");


  check(
    bank.find_by_joint(
      "right_wrist_yaw_joint") ==
      nullptr,
    "right state-only wrist has no virtual motor");


  std::cout
    << "============================================================\n";


  if (
    failures != 0)
  {
    std::cout
      << " LAYER 09-10.06 VIRTUAL MOTOR BACKEND: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.06 VIRTUAL MOTOR BACKEND: PASS\n"
    << "============================================================\n";


  return 0;
}
