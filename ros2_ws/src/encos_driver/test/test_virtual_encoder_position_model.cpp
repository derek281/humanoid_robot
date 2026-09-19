#include <cmath>
#include <cstdint>
#include <iostream>
#include <string>

#include "encos_driver/virtual_encoder_model.hpp"
#include "encos_driver/virtual_encoder_bank.hpp"
#include "encos_driver/virtual_encos_motor_bank.hpp"

using encos_driver::virtual_backend::VirtualEncoderBank;
using encos_driver::virtual_backend::VirtualEncoderModel;
using encos_driver::virtual_backend::VirtualEncosMotorBank;
using encos_driver::virtual_backend::VirtualMotorFault;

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


bool near(
  double left,
  double right,
  double tolerance)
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
    << " LAYER 09-10.08 — VIRTUAL ENCODER POSITION TEST\n"
    << "============================================================\n";


  constexpr std::uint32_t cpr =
    65536U;


  VirtualEncoderModel encoder(
    "test_joint",
    "virtual_can0",
    1U,
    cpr);


  const double resolution =
    encoder.count_resolution_rad();


  check(
    encoder.sample_position_rad(
      0.0),
    "zero position sample accepted");


  check(
    encoder.unwrapped_count() ==
      0,
    "zero position count = 0");


  check(
    encoder.wrapped_count() ==
      0U,
    "zero wrapped count = 0");


  check(
    encoder.turn_count() ==
      0,
    "zero turn count = 0");


  check(
    encoder.sample_position_rad(
      VirtualEncoderModel::kTwoPi),
    "+1 revolution sample accepted");


  check(
    encoder.unwrapped_count() ==
      static_cast<std::int64_t>(
        cpr),
    "+1 revolution unwrapped count = CPR");


  check(
    encoder.wrapped_count() ==
      0U,
    "+1 revolution wrapped count = 0");


  check(
    encoder.turn_count() ==
      1,
    "+1 revolution turn count = 1");


  encoder.force_unwrapped_count(
    -1);


  check(
    encoder.wrapped_count() ==
      cpr - 1U,
    "-1 count wraps to CPR-1");


  check(
    encoder.turn_count() ==
      -1,
    "-1 count has turn_count=-1");


  check(
    near(
      encoder.decoded_position_rad(),
      -resolution,
      1.0e-15),
    "-1 count decodes to -1 encoder resolution");


  const double requested =
    0.123456789;


  check(
    encoder.sample_position_rad(
      requested),
    "arbitrary position sample accepted");


  check(
    std::abs(
      encoder.quantization_error_rad())
      <=
      resolution / 2.0 +
      1.0e-15,
    "quantization error <= half encoder count");


  check(
    !encoder.sample_position_rad(
      std::numeric_limits<double>::
        quiet_NaN()),
    "NaN sample rejected");


  check(
    !encoder.valid(),
    "rejected NaN marks encoder invalid");


  check(
    std::isnan(
      encoder.decoded_position_rad()),
    "invalid encoder returns NaN decoded position");


  auto motors =
    VirtualEncosMotorBank::
      from_generated_manifest(
        2.0,
        0.0);


  auto encoders =
    VirtualEncoderBank::
      from_generated_manifest(
        cpr);


  check(
    motors.size() ==
      23U,
    "motor bank has 23 motors");


  check(
    encoders.size() ==
      23U,
    "encoder bank has 23 encoders");


  check(
    encoders.sample_all_from_motor_bank(
      motors),
    "initial 23-motor encoder sampling succeeds");


  auto * motor =
    motors.find_by_joint(
      "left_hip_pitch_joint");


  auto * hip_encoder =
    encoders.find_by_joint(
      "left_hip_pitch_joint");


  check(
    motor != nullptr,
    "left hip motor found");


  check(
    hip_encoder != nullptr,
    "left hip encoder found");


  if (
    motor != nullptr &&
    hip_encoder != nullptr)
  {
    check(
      motor->command_position(
        0.50),
      "left hip virtual motor command accepted");


    motor->update(
      1.0);


    check(
      encoders.sample_joint_from_motor_bank(
        "left_hip_pitch_joint",
        motors),
      "left hip encoder sampled from motor");


    check(
      near(
        hip_encoder->
          decoded_position_rad(),
        motor->
          true_position_rad(),
        resolution / 2.0 +
          1.0e-12),
      "decoded encoder position matches motor "
      "within quantization resolution");
  }


  auto * neck_motor =
    motors.find_by_joint(
      "neck_yaw_joint");


  auto * neck_encoder =
    encoders.find_by_joint(
      "neck_yaw_joint");


  check(
    neck_motor != nullptr,
    "neck-yaw motor found");


  check(
    neck_encoder != nullptr,
    "neck-yaw encoder found");


  if (
    neck_motor != nullptr &&
    neck_encoder != nullptr)
  {
    neck_motor->set_fault(
      VirtualMotorFault::
        ENCODER_INVALID);


    check(
      !encoders.sample_joint_from_motor_bank(
        "neck_yaw_joint",
        motors),
      "invalid motor encoder propagates sampling failure");


    check(
      !neck_encoder->valid(),
      "encoder bank records invalid neck encoder");


    neck_motor->clear_fault();


    check(
      encoders.sample_joint_from_motor_bank(
        "neck_yaw_joint",
        motors),
      "encoder recovers after motor fault cleared");


    check(
      neck_encoder->valid(),
      "recovered encoder valid");
  }


  check(
    encoders.find_by_joint(
      "left_wrist_yaw_joint") ==
      nullptr,
    "left state-only wrist has no encoder");


  check(
    encoders.find_by_joint(
      "right_wrist_yaw_joint") ==
      nullptr,
    "right state-only wrist has no encoder");


  auto * address_encoder =
    encoders.find_by_address(
      "virtual_can1",
      11U);


  check(
    address_encoder != nullptr,
    "encoder address lookup works");


  if (
    address_encoder != nullptr)
  {
    check(
      address_encoder->joint_name() ==
        "waist_yaw_joint",
      "virtual_can1:11 encoder maps to waist_yaw_joint");
  }


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.08 VIRTUAL ENCODER MODEL: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.08 VIRTUAL ENCODER MODEL: PASS\n"
    << "============================================================\n";


  return 0;
}
