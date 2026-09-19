#include <cmath>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

#include "encos_driver/calibration_data_integrity_validator.hpp"
#include "encos_driver/full_23_joint_virtual_calibration.hpp"

using encos_driver::calibration::
  CalibrationDataIntegrityValidator;

using encos_driver::calibration::
  CalibrationRecord;

using encos_driver::calibration::
  CalibrationState;

using encos_driver::calibration::
  Full23JointVirtualCalibration;

using encos_driver::calibration::
  MappingStatus;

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


std::vector<CalibrationRecord>
make_valid_database()
{
  Full23JointVirtualCalibration
    sweep;


  const auto summary =
    sweep.run();


  if (!summary.accepted)
  {
    return {};
  }


  std::vector<CalibrationRecord>
    records;


  records.reserve(
    23U);


  for (
    const auto & address :
    Full23JointVirtualCalibration::
      topology())
  {
    const auto * record =
      sweep.workflow().record(
        address.joint_name);


    if (record == nullptr)
    {
      return {};
    }


    records.push_back(
      *record);
  }


  return records;
}


void expect_reject(
  const CalibrationDataIntegrityValidator & validator,
  const CalibrationRecord & record,
  const std::string & expected_code,
  const std::string & label)
{
  const auto result =
    validator.validate_record(
      record,
      false);


  check(
    !result.valid,
    label +
      " rejected");


  check(
    result.code ==
      expected_code,
    label +
      " code=" +
      expected_code);
}


void expect_db_reject(
  const CalibrationDataIntegrityValidator & validator,
  const std::vector<CalibrationRecord> & records,
  const std::string & expected_code,
  const std::string & label)
{
  const auto result =
    validator.validate_database(
      records,
      false);


  check(
    !result.valid,
    label +
      " rejected");


  check(
    result.code ==
      expected_code,
    label +
      " code=" +
      expected_code);
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.34 — C++ CALIBRATION DATA FAULT TEST\n"
    << "============================================================\n";


  CalibrationDataIntegrityValidator
    validator;


  const auto baseline =
    make_valid_database();


  check(
    baseline.size() == 23U,
    "baseline fully calibrated database has 23 records");


  check(
    validator.validate_database(
      baseline,
      false).valid,
    "baseline VERIFIED/VALID/VIRTUAL_VERIFIED database accepted");


  if (baseline.empty())
  {
    return 1;
  }


  const CalibrationRecord
    good =
      baseline.front();


  {
    auto record = good;
    record.joint_name =
      "left_wrist_yaw_joint";

    expect_reject(
      validator,
      record,
      "UNKNOWN_OR_STATE_ONLY_JOINT",
      "state-only wrist record");
  }


  {
    auto record = good;
    record.schema_version =
      2U;

    expect_reject(
      validator,
      record,
      "INVALID_SCHEMA_VERSION",
      "invalid schema version");
  }


  {
    auto record = good;
    record.bus_name.reset();

    expect_reject(
      validator,
      record,
      "MAPPED_WITHOUT_BUS",
      "mapped record missing bus");
  }


  {
    auto record = good;
    record.motor_id.reset();

    expect_reject(
      validator,
      record,
      "MAPPED_WITHOUT_MOTOR_ID",
      "mapped record missing motor ID");
  }


  {
    auto record = good;
    record.direction_sign =
      0;

    expect_reject(
      validator,
      record,
      "INVALID_DIRECTION_SIGN",
      "invalid direction_sign=0");
  }


  {
    auto record = good;
    record.encoder_zero =
      std::numeric_limits<double>::
        quiet_NaN();

    expect_reject(
      validator,
      record,
      "NONFINITE_ENCODER_ZERO",
      "NaN encoder_zero");
  }


  {
    auto record = good;
    record.ros_zero =
      std::numeric_limits<double>::
        infinity();

    expect_reject(
      validator,
      record,
      "NONFINITE_ROS_ZERO",
      "infinite ros_zero");
  }


  {
    auto record = good;
    record.zero_offset =
      std::numeric_limits<double>::
        quiet_NaN();

    expect_reject(
      validator,
      record,
      "NONFINITE_ZERO_OFFSET",
      "NaN zero_offset");
  }


  {
    auto record = good;
    record.mechanical_min =
      2.0;

    record.mechanical_max =
      -2.0;

    expect_reject(
      validator,
      record,
      "REVERSED_MECHANICAL_LIMITS",
      "reversed mechanical limits");
  }


  {
    auto record = good;

    record.operating_min =
      *record.mechanical_min;

    expect_reject(
      validator,
      record,
      "OPERATING_MIN_OUTSIDE_MECHANICAL",
      "operating_min on mechanical_min");
  }


  {
    auto record = good;

    record.operating_max =
      *record.mechanical_max;

    expect_reject(
      validator,
      record,
      "OPERATING_MAX_OUTSIDE_MECHANICAL",
      "operating_max on mechanical_max");
  }


  {
    auto record = good;

    record.operating_min =
      0.5;

    record.operating_max =
      -0.5;

    expect_reject(
      validator,
      record,
      "REVERSED_OPERATING_LIMITS",
      "reversed operating limits");
  }


  {
    auto record = good;

    record.validation_state =
      ValidationState::NOT_VALIDATED;

    expect_reject(
      validator,
      record,
      "VALIDATED_WITHOUT_VALIDATION_VALID",
      "VERIFIED without validation_state=VALID");
  }


  {
    auto record = good;

    record.verification_state =
      VerificationState::NOT_VERIFIED;

    expect_reject(
      validator,
      record,
      "VERIFIED_WITHOUT_VERIFICATION_STATE",
      "VERIFIED without verification_state");
  }


  {
    auto record = good;

    record.calibration_state =
      CalibrationState::VALIDATED;

    record.verification_state =
      VerificationState::VIRTUAL_VERIFIED;

    expect_reject(
      validator,
      record,
      "VERIFICATION_STATE_WITHOUT_VERIFIED",
      "VIRTUAL_VERIFIED on non-VERIFIED state");
  }


  {
    auto record = good;

    record.verification_state =
      VerificationState::HARDWARE_VERIFIED;

    expect_reject(
      validator,
      record,
      "HARDWARE_VERIFIED_IN_VIRTUAL_MODE",
      "virtual database HARDWARE_VERIFIED claim");
  }


  {
    auto record = good;

    record.mapping_status =
      MappingStatus::UNMAPPED;

    expect_reject(
      validator,
      record,
      "UNMAPPED_HAS_PHYSICAL_IDENTITY",
      "mapping-state inconsistency");
  }


  {
    auto records =
      baseline;

    records.pop_back();

    expect_db_reject(
      validator,
      records,
      "WRONG_RECORD_COUNT",
      "missing command joint");
  }


  {
    auto records =
      baseline;

    records.back().joint_name =
      records.front().joint_name;

    expect_db_reject(
      validator,
      records,
      "DUPLICATE_JOINT_NAME",
      "duplicate joint name");
  }


  {
    auto records =
      baseline;

    records[1].bus_name =
      records[0].bus_name;

    records[1].motor_id =
      records[0].motor_id;

    expect_db_reject(
      validator,
      records,
      "DUPLICATE_MOTOR_ADDRESS",
      "duplicate motor address");
  }


  {
    auto records =
      baseline;

    records.back().joint_name =
      "right_wrist_yaw_joint";

    expect_db_reject(
      validator,
      records,
      "UNKNOWN_OR_STATE_ONLY_JOINT",
      "state-only wrist injected into database");
  }


  check(
    validator.validate_database(
      baseline,
      false).valid,
    "baseline remains unchanged after all injected faults");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.34 C++ CALIBRATION DATA FAULT TEST: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.34 C++ CALIBRATION DATA FAULT TEST: PASS\n"
    << "============================================================\n";

  return 0;
}
