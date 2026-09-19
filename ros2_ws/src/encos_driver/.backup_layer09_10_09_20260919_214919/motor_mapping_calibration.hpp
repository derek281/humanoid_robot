#pragma once

#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <unordered_set>
#include <vector>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/calibration_state_machine.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

namespace encos_driver
{
namespace calibration
{

struct MappingCandidate
{
  std::string joint_name;
  std::string bus_name;

  std::uint16_t motor_id{0U};
};


struct MappingOperationResult
{
  bool accepted{false};

  std::string joint_name;
  std::string bus_name;

  std::optional<std::uint16_t>
    motor_id;

  std::string reason;
};


class MotorMappingCalibration
{
public:

  explicit MotorMappingCalibration(
    virtual_backend::VirtualDualCanBackend &
      backend)
  : backend_(backend)
  {
  }


  [[nodiscard]]
  std::optional<MappingCandidate>
  discover(
    const std::string & bus_name,
    std::uint16_t motor_id) const
  {
    if (
      !backend_.has_motor(
        bus_name,
        motor_id))
    {
      return std::nullopt;
    }

    const std::string joint_name =
      backend_.joint_for_address(
        bus_name,
        motor_id);

    if (
      joint_name.empty())
    {
      return std::nullopt;
    }

    return MappingCandidate{
      joint_name,
      bus_name,
      motor_id
    };
  }


  [[nodiscard]]
  std::vector<MappingCandidate>
  scan_bus(
    const std::string & bus_name) const
  {
    std::vector<MappingCandidate>
      output;

    for (
      const auto & entry :
      virtual_backend::
        kVirtualMotorManifest)
    {
      if (
        bus_name !=
        entry.bus_name)
      {
        continue;
      }

      if (
        !backend_.has_motor(
          entry.bus_name,
          entry.motor_id))
      {
        continue;
      }

      output.push_back(
        MappingCandidate{
          entry.joint_name,
          entry.bus_name,
          entry.motor_id
        });
    }

    return output;
  }


  [[nodiscard]]
  bool joint_is_command_joint(
    const std::string & joint_name) const
  {
    for (
      const auto & entry :
      virtual_backend::
        kVirtualMotorManifest)
    {
      if (
        joint_name ==
        entry.joint_name)
      {
        return true;
      }
    }

    return false;
  }


  [[nodiscard]]
  bool address_reserved(
    const std::string & bus_name,
    std::uint16_t motor_id) const
  {
    return
      reserved_addresses_.find(
        address_key(
          bus_name,
          motor_id)) !=
      reserved_addresses_.end();
  }


  [[nodiscard]]
  bool joint_reserved(
    const std::string & joint_name) const
  {
    return
      reserved_joints_.find(
        joint_name) !=
      reserved_joints_.end();
  }


  [[nodiscard]]
  std::size_t mapped_count() const noexcept
  {
    return
      reserved_joints_.size();
  }


  MappingOperationResult map_joint(
    CalibrationRecord & record,
    const std::string & bus_name,
    std::uint16_t motor_id)
  {
    MappingOperationResult result;

    result.joint_name =
      record.joint_name;

    result.bus_name =
      bus_name;

    result.motor_id =
      motor_id;


    if (
      !joint_is_command_joint(
        record.joint_name))
    {
      result.reason =
        "joint is not a calibration command joint";

      return result;
    }


    if (
      record.calibration_state !=
      CalibrationState::NOT_MAPPED)
    {
      result.reason =
        "record state must be NOT_MAPPED";

      return result;
    }


    if (
      record.mapping_status !=
      MappingStatus::UNMAPPED)
    {
      result.reason =
        "mapping_status must be UNMAPPED";

      return result;
    }


    if (
      joint_reserved(
        record.joint_name))
    {
      result.reason =
        "logical joint already reserved";

      return result;
    }


    if (
      address_reserved(
        bus_name,
        motor_id))
    {
      result.reason =
        "motor address already reserved";

      return result;
    }


    const auto candidate =
      discover(
        bus_name,
        motor_id);


    if (
      !candidate.has_value())
    {
      result.reason =
        "virtual motor was not discovered";

      return result;
    }


    if (
      candidate->joint_name !=
      record.joint_name)
    {
      result.reason =
        "discovered motor does not match "
        "selected logical joint";

      return result;
    }


    const auto previous_bus =
      record.bus_name;

    const auto previous_motor =
      record.motor_id;

    const auto previous_mapping =
      record.mapping_status;

    const auto previous_state =
      record.calibration_state;


    record.bus_name =
      bus_name;

    record.motor_id =
      motor_id;

    record.mapping_status =
      MappingStatus::MAPPED;


    CalibrationStateMachine machine(
      record);


    const auto transition =
      machine.transition(
        CalibrationState::MAPPED);


    if (
      !transition.accepted)
    {
      record.bus_name =
        previous_bus;

      record.motor_id =
        previous_motor;

      record.mapping_status =
        previous_mapping;

      record.calibration_state =
        previous_state;

      result.reason =
        "state-machine transition rejected: " +
        transition.reason;

      return result;
    }


    reserved_joints_.insert(
      record.joint_name);

    reserved_addresses_.insert(
      address_key(
        bus_name,
        motor_id));


    result.accepted =
      true;

    result.reason =
      "mapping accepted";

    return result;
  }


  MappingOperationResult reset_mapping(
    CalibrationRecord & record)
  {
    MappingOperationResult result;

    result.joint_name =
      record.joint_name;

    result.bus_name =
      record.bus_name.value_or(
        "");

    result.motor_id =
      record.motor_id;


    if (
      record.calibration_state !=
      CalibrationState::MAPPED)
    {
      result.reason =
        "reset requires calibration_state=MAPPED";

      return result;
    }


    if (
      record.mapping_status !=
      MappingStatus::MAPPED)
    {
      result.reason =
        "reset requires mapping_status=MAPPED";

      return result;
    }


    if (
      record.bus_name.has_value() &&
      record.motor_id.has_value())
    {
      reserved_addresses_.erase(
        address_key(
          *record.bus_name,
          static_cast<std::uint16_t>(
            *record.motor_id)));
    }


    reserved_joints_.erase(
      record.joint_name);


    CalibrationStateMachine machine(
      record);

    machine.reset_to_not_mapped();


    result.accepted =
      true;

    result.reason =
      "mapping reset";

    return result;
  }


private:

  static std::string address_key(
    const std::string & bus_name,
    std::uint16_t motor_id)
  {
    return
      bus_name +
      ":" +
      std::to_string(
        motor_id);
  }


  virtual_backend::VirtualDualCanBackend &
    backend_;

  std::unordered_set<std::string>
    reserved_joints_;

  std::unordered_set<std::string>
    reserved_addresses_;
};

}  // namespace calibration
}  // namespace encos_driver
