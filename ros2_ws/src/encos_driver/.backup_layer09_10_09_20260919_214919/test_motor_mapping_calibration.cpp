#include <cstddef>
#include <iostream>
#include <string>
#include <vector>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/motor_mapping_calibration.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

using encos_driver::calibration::CalibrationRecord;
using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::MappingStatus;
using encos_driver::calibration::MotorMappingCalibration;
using encos_driver::calibration::VerificationState;
using encos_driver::virtual_backend::VirtualDualCanBackend;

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


CalibrationRecord make_unmapped(
  const std::string & joint_name)
{
  CalibrationRecord record;

  record.joint_name =
    joint_name;

  record.mapping_status =
    MappingStatus::UNMAPPED;

  record.calibration_state =
    CalibrationState::NOT_MAPPED;

  record.verification_state =
    VerificationState::NOT_VERIFIED;

  return record;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.09 — MOTOR MAPPING CALIBRATION TEST\n"
    << "============================================================\n";


  VirtualDualCanBackend backend;

  MotorMappingCalibration mapper(
    backend);


  const auto can0 =
    mapper.scan_bus(
      "virtual_can0");

  const auto can1 =
    mapper.scan_bus(
      "virtual_can1");


  check(
    can0.size() == 12U,
    "virtual_can0 discovers 12 motors");


  check(
    can1.size() == 11U,
    "virtual_can1 discovers 11 motors");


  check(
    mapper.scan_bus(
      "unknown_can").empty(),
    "unknown bus discovers no motors");


  const auto discovered =
    mapper.discover(
      "virtual_can0",
      4U);


  check(
    discovered.has_value(),
    "virtual_can0:4 discovered");


  if (
    discovered.has_value())
  {
    check(
      discovered->joint_name ==
        "left_hip_pitch_joint",
      "virtual_can0:4 identity correct");
  }


  check(
    !mapper.discover(
      "virtual_can0",
      100U).has_value(),
    "unknown motor ID rejected");


  CalibrationRecord wrist =
    make_unmapped(
      "left_wrist_yaw_joint");


  const auto wrist_result =
    mapper.map_joint(
      wrist,
      "virtual_can0",
      1U);


  check(
    !wrist_result.accepted,
    "state-only wrist mapping rejected");


  check(
    wrist.calibration_state ==
      CalibrationState::NOT_MAPPED,
    "rejected wrist state preserved");


  check(
    wrist.mapping_status ==
      MappingStatus::UNMAPPED,
    "rejected wrist mapping status preserved");


  CalibrationRecord wrong =
    make_unmapped(
      "left_hip_pitch_joint");


  const auto wrong_result =
    mapper.map_joint(
      wrong,
      "virtual_can0",
      5U);


  check(
    !wrong_result.accepted,
    "wrong motor-to-joint mapping rejected");


  check(
    !wrong.bus_name.has_value(),
    "wrong mapping does not write bus_name");


  check(
    !wrong.motor_id.has_value(),
    "wrong mapping does not write motor_id");


  check(
    wrong.calibration_state ==
      CalibrationState::NOT_MAPPED,
    "wrong mapping preserves NOT_MAPPED state");


  CalibrationRecord hip =
    make_unmapped(
      "left_hip_pitch_joint");


  const auto hip_result =
    mapper.map_joint(
      hip,
      "virtual_can0",
      4U);


  check(
    hip_result.accepted,
    "correct left hip mapping accepted");


  check(
    hip.mapping_status ==
      MappingStatus::MAPPED,
    "successful mapping_status=MAPPED");


  check(
    hip.calibration_state ==
      CalibrationState::MAPPED,
    "successful state transition to MAPPED");


  check(
    hip.bus_name.has_value() &&
    *hip.bus_name ==
      "virtual_can0",
    "successful mapping writes bus_name");


  check(
    hip.motor_id.has_value() &&
    *hip.motor_id ==
      4,
    "successful mapping writes motor_id");


  check(
    !hip.direction_sign.has_value(),
    "mapping does not fabricate direction");


  check(
    !hip.encoder_zero.has_value(),
    "mapping does not fabricate encoder zero");


  check(
    !hip.zero_offset.has_value(),
    "mapping does not fabricate zero offset");


  check(
    !hip.mechanical_min.has_value() &&
    !hip.mechanical_max.has_value(),
    "mapping does not fabricate mechanical limits");


  check(
    hip.verification_state ==
      VerificationState::NOT_VERIFIED,
    "mapping does not create verification claim");


  CalibrationRecord duplicate_joint =
    make_unmapped(
      "left_hip_pitch_joint");


  const auto duplicate_joint_result =
    mapper.map_joint(
      duplicate_joint,
      "virtual_can0",
      4U);


  check(
    !duplicate_joint_result.accepted,
    "duplicate logical joint mapping rejected");


  CalibrationRecord already_mapped =
    make_unmapped(
      "left_knee_joint");

  already_mapped.mapping_status =
    MappingStatus::MAPPED;

  already_mapped.calibration_state =
    CalibrationState::MAPPED;

  already_mapped.bus_name =
    "virtual_can0";

  already_mapped.motor_id =
    7;


  const auto already_result =
    mapper.map_joint(
      already_mapped,
      "virtual_can0",
      7U);


  check(
    !already_result.accepted,
    "mapping operation requires NOT_MAPPED state");


  const auto reset_result =
    mapper.reset_mapping(
      hip);


  check(
    reset_result.accepted,
    "explicit mapping reset accepted");


  check(
    hip.calibration_state ==
      CalibrationState::NOT_MAPPED,
    "reset returns calibration state to NOT_MAPPED");


  check(
    hip.mapping_status ==
      MappingStatus::UNMAPPED,
    "reset returns mapping status to UNMAPPED");


  check(
    !hip.bus_name.has_value(),
    "reset clears bus_name");


  check(
    !hip.motor_id.has_value(),
    "reset clears motor_id");


  const auto remap_result =
    mapper.map_joint(
      hip,
      "virtual_can0",
      4U);


  check(
    remap_result.accepted,
    "mapping accepted again after explicit reset");


  VirtualDualCanBackend full_backend;

  MotorMappingCalibration full_mapper(
    full_backend);

  std::vector<CalibrationRecord>
    records;

  records.reserve(
    23U);


  for (
    const auto & entry :
    encos_driver::
      virtual_backend::
        kVirtualMotorManifest)
  {
    records.push_back(
      make_unmapped(
        entry.joint_name));
  }


  std::size_t mapped_count =
    0U;


  for (
    std::size_t index = 0U;
    index < records.size();
    ++index)
  {
    const auto & manifest =
      encos_driver::
        virtual_backend::
          kVirtualMotorManifest[
            index];

    const auto result =
      full_mapper.map_joint(
        records[index],
        manifest.bus_name,
        manifest.motor_id);

    if (
      result.accepted)
    {
      ++mapped_count;
    }
    else
    {
      std::cout
        << "FAIL: full mapping rejected for "
        << manifest.joint_name
        << ": "
        << result.reason
        << '\n';

      ++failures;
    }
  }


  check(
    mapped_count == 23U,
    "full session maps all 23 command joints");


  check(
    full_mapper.mapped_count() ==
      23U,
    "mapping session reservation count = 23");


  std::size_t mapped_state_count =
    0U;


  for (
    const auto & record :
    records)
  {
    if (
      record.mapping_status ==
        MappingStatus::MAPPED &&
      record.calibration_state ==
        CalibrationState::MAPPED)
    {
      ++mapped_state_count;
    }


    check(
      !record.direction_sign.has_value(),
      record.joint_name +
      " direction remains unknown");


    check(
      !record.encoder_zero.has_value(),
      record.joint_name +
      " encoder zero remains unknown");


    check(
      record.verification_state ==
        VerificationState::NOT_VERIFIED,
      record.joint_name +
      " remains NOT_VERIFIED");
  }


  check(
    mapped_state_count == 23U,
    "all 23 records end in MAPPED state");


  std::cout
    << "============================================================\n";


  if (
    failures != 0)
  {
    std::cout
      << " LAYER 09-10.09 MOTOR MAPPING CALIBRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.09 MOTOR MAPPING CALIBRATION: PASS\n"
    << "============================================================\n";


  return 0;
}
