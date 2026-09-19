#include <cmath>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/driver_core.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/hardware_interface_calibration_integration.hpp"

using encos_driver::BusConfig;
using encos_driver::DriverConfig;
using encos_driver::JointConfig;
using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::HardwareCalibrationIntegrationPolicy;
using encos_driver::calibration::HardwareInterfaceCalibrationIntegration;
using encos_driver::calibration::MappingStatus;
using encos_driver::calibration::ValidationState;
using encos_driver::calibration::VerificationState;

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
  double lhs,
  double rhs,
  double tolerance = 1.0e-12)
{
  return
    std::abs(
      lhs - rhs) <=
    tolerance;
}


DriverConfig make_virtual_driver_config()
{
  DriverConfig config;

  BusConfig can0;
  can0.interface_name =
    "virtual_can0";

  BusConfig can1;
  can1.interface_name =
    "virtual_can1";

  config.buses.push_back(
    can0);

  config.buses.push_back(
    can1);

  for (const auto & entry :
    encos_driver::virtual_backend::
      kVirtualMotorManifest)
  {
    JointConfig joint;

    joint.name =
      entry.joint_name;

    joint.group_name =
      "virtual_test";

    joint.actuator_model =
      "VIRTUAL_TEST_ONLY";

    joint.actuator_id =
      entry.motor_id;

    joint.bus_index =
      std::string(entry.bus_name) ==
        "virtual_can0" ?
      0U :
      1U;

    joint.direction =
      1;

    joint.position_offset_rad =
      0.0;

    joint.position_min_rad =
      -9.0;

    joint.position_max_rad =
      9.0;

    joint.velocity_max_rad_s =
      1.5;

    joint.current_max_a =
      2.0;

    joint.torque_max_nm =
      3.0;

    joint.torque_constant_nm_per_a =
      1.4;

    joint.default_kp =
      10.0;

    joint.default_kd =
      0.2;

    config.joints.push_back(
      joint);
  }

  return config;
}


CalibrationRecord make_validated_record(
  const std::string & joint_name,
  const std::string & bus_name,
  std::uint16_t motor_id,
  int direction,
  double zero_offset,
  double mechanical_min,
  double mechanical_max,
  double operating_min,
  double operating_max,
  VerificationState verification =
    VerificationState::NOT_VERIFIED)
{
  CalibrationRecord record;

  record.joint_name =
    joint_name;

  record.bus_name =
    bus_name;

  record.motor_id =
    motor_id;

  record.mapping_status =
    MappingStatus::MAPPED;

  record.direction_sign =
    direction;

  record.encoder_zero =
    0.0;

  record.ros_zero =
    zero_offset;

  record.zero_offset =
    zero_offset;

  record.mechanical_min =
    mechanical_min;

  record.mechanical_max =
    mechanical_max;

  record.operating_min =
    operating_min;

  record.operating_max =
    operating_max;

  record.calibration_state =
    CalibrationState::VALIDATED;

  record.validation_state =
    ValidationState::VALID;

  record.verification_state =
    verification;

  return record;
}


std::vector<CalibrationRecord>
make_full_record_set()
{
  std::vector<CalibrationRecord>
    records;

  records.reserve(
    23U);

  std::size_t index =
    0U;

  for (const auto & entry :
    encos_driver::virtual_backend::
      kVirtualMotorManifest)
  {
    const int direction =
      index % 2U == 0U ?
      1 :
      -1;

    const double offset =
      0.01 *
      static_cast<double>(
        index + 1U);

    const double mechanical_min =
      -1.20 -
      0.01 *
      static_cast<double>(
        index);

    const double mechanical_max =
      1.20 +
      0.01 *
      static_cast<double>(
        index);

    const double operating_min =
      mechanical_min +
      0.10;

    const double operating_max =
      mechanical_max -
      0.10;

    records.push_back(
      make_validated_record(
        entry.joint_name,
        entry.bus_name,
        entry.motor_id,
        direction,
        offset,
        mechanical_min,
        mechanical_max,
        operating_min,
        operating_max));

    ++index;
  }

  return records;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.16 — ENCOS HARDWARE INTERFACE CALIBRATION INTEGRATION TEST\n"
    << "============================================================\n";


  DriverConfig config =
    make_virtual_driver_config();


  HardwareInterfaceCalibrationIntegration
    integration;


  check(
    !integration.policy().
      require_hardware_verified,
    "software-only integration does not require hardware verification");


  auto one =
    make_validated_record(
      "left_hip_pitch_joint",
      "virtual_can0",
      4U,
      -1,
      0.25,
      -1.0,
      1.0,
      -0.9,
      0.9);


  check(
    integration.record_valid(
      one),
    "validated software-only calibration record accepted");


  check(
    integration.identity_matches(
      config,
      one),
    "joint/bus/motor identity matches DriverConfig");


  const auto one_result =
    integration.apply_record(
      config,
      one);


  check(
    one_result.accepted,
    "single calibration record applied");


  const auto index =
    HardwareInterfaceCalibrationIntegration::
      find_driver_joint(
        config,
        "left_hip_pitch_joint");


  check(
    index.has_value(),
    "mapped DriverConfig joint found");


  if (index.has_value())
  {
    const auto & joint =
      config.joints[*index];

    check(
      joint.direction == -1,
      "direction_sign -> JointConfig.direction");

    check(
      near(
        joint.position_offset_rad,
        0.25),
      "zero_offset -> JointConfig.position_offset_rad");

    check(
      near(
        joint.position_min_rad,
        -0.9),
      "operating_min -> JointConfig.position_min_rad");

    check(
      near(
        joint.position_max_rad,
        0.9),
      "operating_max -> JointConfig.position_max_rad");

    check(
      near(
        joint.velocity_max_rad_s,
        1.5),
      "velocity limit preserved");

    check(
      near(
        joint.current_max_a,
        2.0),
      "current limit preserved");

    check(
      joint.actuator_id == 4U,
      "motor ID preserved");

    check(
      joint.bus_index == 0U,
      "bus index preserved");
  }


  DriverConfig mismatch_config =
    make_virtual_driver_config();

  auto mismatch =
    one;

  mismatch.motor_id =
    5U;


  const auto before_direction =
    mismatch_config.joints[3U].
      direction;

  const auto mismatch_result =
    integration.apply_record(
      mismatch_config,
      mismatch);


  check(
    !mismatch_result.accepted,
    "wrong motor identity rejected");


  check(
    mismatch_config.joints[3U].
      direction ==
    before_direction,
    "identity failure does not mutate DriverConfig");


  auto bad_range =
    one;

  bad_range.operating_min =
    -1.1;


  check(
    !integration.record_valid(
      bad_range),
    "operating limit outside mechanical range rejected");


  auto wrist =
    one;

  wrist.joint_name =
    "left_wrist_yaw_joint";


  check(
    !integration.record_valid(
      wrist),
    "state-only wrist calibration integration rejected");


  DriverConfig full_config =
    make_virtual_driver_config();

  const auto records =
    make_full_record_set();


  const auto full_result =
    integration.apply_all(
      full_config,
      records);


  check(
    full_result.accepted,
    "atomic 23-joint calibration apply accepted");


  check(
    full_result.applied_joint_count ==
      23U,
    "exactly 23 calibration records applied");


  std::size_t correct_count =
    0U;


  for (
    std::size_t i = 0U;
    i < records.size();
    ++i)
  {
    const auto & record =
      records[i];

    const auto joint_index =
      HardwareInterfaceCalibrationIntegration::
        find_driver_joint(
          full_config,
          record.joint_name);

    if (!joint_index.has_value())
    {
      continue;
    }

    const auto & joint =
      full_config.joints[
        *joint_index];

    if (
      joint.direction ==
        *record.direction_sign &&
      near(
        joint.position_offset_rad,
        *record.zero_offset) &&
      near(
        joint.position_min_rad,
        *record.operating_min) &&
      near(
        joint.position_max_rad,
        *record.operating_max))
    {
      ++correct_count;
    }
  }


  check(
    correct_count == 23U,
    "all 23 DriverConfig joints contain calibrated transform/operating limits");


  DriverConfig atomic_failure_config =
    make_virtual_driver_config();

  auto bad_records =
    make_full_record_set();

  bad_records[10U].motor_id =
    static_cast<std::uint16_t>(
      *bad_records[10U].motor_id +
      100U);


  const auto before_atomic =
    atomic_failure_config;


  const auto atomic_failure =
    integration.apply_all(
      atomic_failure_config,
      bad_records);


  check(
    !atomic_failure.accepted,
    "invalid record rejects full atomic batch");


  bool unchanged =
    atomic_failure_config.joints.size() ==
      before_atomic.joints.size();


  if (unchanged)
  {
    for (
      std::size_t i = 0U;
      i < before_atomic.joints.size();
      ++i)
    {
      const auto & lhs =
        atomic_failure_config.joints[i];

      const auto & rhs =
        before_atomic.joints[i];

      if (
        lhs.direction !=
          rhs.direction ||
        !near(
          lhs.position_offset_rad,
          rhs.position_offset_rad) ||
        !near(
          lhs.position_min_rad,
          rhs.position_min_rad) ||
        !near(
          lhs.position_max_rad,
          rhs.position_max_rad))
      {
        unchanged =
          false;

        break;
      }
    }
  }


  check(
    unchanged,
    "failed atomic batch leaves DriverConfig unchanged");


  DriverConfig duplicate_config =
    make_virtual_driver_config();

  auto duplicate_records =
    make_full_record_set();

  duplicate_records[1U] =
    duplicate_records[0U];


  const auto duplicate_result =
    integration.apply_all(
      duplicate_config,
      duplicate_records);


  check(
    !duplicate_result.accepted,
    "duplicate calibration joint record rejected");


  HardwareCalibrationIntegrationPolicy
    hardware_policy;

  hardware_policy.require_hardware_verified =
    true;


  HardwareInterfaceCalibrationIntegration
    hardware_integration(
      hardware_policy);


  auto not_hw_verified =
    one;


  check(
    !hardware_integration.record_valid(
      not_hw_verified),
    "hardware policy rejects merely VALIDATED record");


  auto hw_verified =
    one;

  hw_verified.calibration_state =
    CalibrationState::VERIFIED;

  hw_verified.verification_state =
    VerificationState::
      HARDWARE_VERIFIED;


  check(
    hardware_integration.record_valid(
      hw_verified),
    "hardware policy accepts VERIFIED/HARDWARE_VERIFIED record");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.16 ENCOS HARDWARE INTERFACE CALIBRATION INTEGRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.16 ENCOS HARDWARE INTERFACE CALIBRATION INTEGRATION: PASS\n"
    << "============================================================\n";


  return 0;
}
