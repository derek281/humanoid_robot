#include <iostream>
#include <string>

#include "encos_driver/calibration_record.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::MappingStatus;
using encos_driver::calibration::ValidationState;
using encos_driver::calibration::VerificationState;
using encos_driver::calibration::kCalibrationSchemaVersion;
using encos_driver::calibration::to_string;

namespace
{

int failures = 0;

void check(bool condition, const std::string & message)
{
  if (condition) {
    std::cout << "PASS: " << message << '\n';
  } else {
    std::cout << "FAIL: " << message << '\n';
    ++failures;
  }
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.03 C++ CALIBRATION RECORD SELF TEST\n"
    << "============================================================\n";

  CalibrationRecord uncommissioned;

  uncommissioned.joint_name =
    "left_hip_pitch_joint";

  uncommissioned.calibration_state =
    CalibrationState::NOT_MAPPED;

  check(
    uncommissioned.schema_version ==
      kCalibrationSchemaVersion,
    "schema version defaults to canonical version");

  check(
    !uncommissioned.bus_name.has_value(),
    "uncommissioned bus_name is unknown");

  check(
    !uncommissioned.motor_id.has_value(),
    "uncommissioned motor_id is unknown");

  check(
    !uncommissioned.direction_sign.has_value(),
    "uncommissioned direction is unknown");

  check(
    !uncommissioned.zero_offset.has_value(),
    "uncommissioned zero offset is unknown");

  check(
    !uncommissioned.mechanical_min.has_value() &&
    !uncommissioned.mechanical_max.has_value(),
    "uncommissioned mechanical limits are unknown");

  check(
    !uncommissioned.hardware_verified(),
    "uncommissioned motor is not hardware verified");

  CalibrationRecord virtual_record;

  virtual_record.joint_name =
    "left_hip_pitch_joint";

  virtual_record.bus_name =
    "virtual_can0";

  virtual_record.motor_id =
    static_cast<std::uint16_t>(1);

  virtual_record.mapping_status =
    MappingStatus::MAPPED;

  virtual_record.direction_sign =
    -1;

  virtual_record.encoder_zero =
    0.25;

  virtual_record.ros_zero =
    0.0;

  virtual_record.zero_offset =
    0.25;

  virtual_record.mechanical_min =
    -1.5;

  virtual_record.mechanical_max =
    1.2;

  virtual_record.operating_min =
    -1.4;

  virtual_record.operating_max =
    1.1;

  virtual_record.calibration_state =
    CalibrationState::VERIFIED;

  virtual_record.validation_state =
    ValidationState::VALID;

  virtual_record.verification_state =
    VerificationState::VIRTUAL_VERIFIED;

  virtual_record.timestamp =
    "2026-09-19T00:00:00Z";

  check(
    virtual_record.mapping_complete(),
    "virtual mapping is complete");

  check(
    virtual_record.direction_known(),
    "virtual direction is known");

  check(
    virtual_record.zero_known(),
    "virtual zero is known");

  check(
    virtual_record.mechanical_limits_valid(),
    "virtual mechanical limits are valid");

  check(
    virtual_record.operating_limits_valid(),
    "virtual operating limits are valid");

  check(
    virtual_record.virtual_verified(),
    "virtual record can be virtually verified");

  check(
    !virtual_record.hardware_verified(),
    "virtual verification does not imply hardware verification");

  CalibrationRecord invalid_direction =
    virtual_record;

  invalid_direction.direction_sign = 0;

  check(
    !invalid_direction.direction_known(),
    "direction_sign=0 is rejected");

  CalibrationRecord invalid_mechanical =
    virtual_record;

  invalid_mechanical.mechanical_min =
    2.0;

  invalid_mechanical.mechanical_max =
    1.0;

  check(
    !invalid_mechanical.mechanical_limits_valid(),
    "reversed mechanical limits are rejected");

  CalibrationRecord invalid_operating =
    virtual_record;

  invalid_operating.operating_min =
    -2.0;

  check(
    !invalid_operating.operating_limits_valid(),
    "operating limit outside mechanical envelope is rejected");

  std::cout
    << "Calibration state: "
    << to_string(virtual_record.calibration_state)
    << '\n';

  std::cout
    << "Verification state: "
    << to_string(virtual_record.verification_state)
    << '\n';

  std::cout
    << "Schema version: "
    << virtual_record.schema_version
    << '\n';

  std::cout
    << "============================================================\n";

  if (failures != 0) {
    std::cout
      << " LAYER 09-10.03 C++ DATA MODEL: FAIL\n"
      << " Failure count: "
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }

  std::cout
    << " LAYER 09-10.03 C++ DATA MODEL: PASS\n"
    << "============================================================\n";

  return 0;
}
