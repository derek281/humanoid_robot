#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/calibration_state_machine.hpp"
#include "encos_driver/generated_virtual_motor_manifest.hpp"
#include "encos_driver/virtual_dual_can_backend.hpp"

namespace encos_driver
{
namespace calibration
{

struct DirectionCalibrationSample
{
  double reference_delta_rad{0.0};
  double motor_delta_rad{0.0};
};


struct DirectionCalibrationConfig
{
  std::size_t minimum_sample_count{3U};

  double minimum_reference_delta_rad{0.01};

  double minimum_motor_delta_rad{0.001};
};


struct DirectionCalibrationResult
{
  bool accepted{false};

  std::optional<int> direction_sign;

  std::size_t accepted_sample_count{0U};

  std::string reason;
};


class DirectionCalibration
{
public:
  explicit DirectionCalibration(
    virtual_backend::VirtualDualCanBackend & backend,
    DirectionCalibrationConfig config = {})
  : backend_(backend),
    config_(config)
  {
  }


  [[nodiscard]]
  const DirectionCalibrationConfig &
  config() const noexcept
  {
    return config_;
  }


  [[nodiscard]]
  bool joint_is_command_joint(
    const std::string & joint_name) const
  {
    for (const auto & entry :
      virtual_backend::kVirtualMotorManifest)
    {
      if (joint_name == entry.joint_name)
      {
        return true;
      }
    }

    return false;
  }


  [[nodiscard]]
  bool mapping_identity_valid(
    const CalibrationRecord & record) const
  {
    if (!record.bus_name.has_value())
    {
      return false;
    }

    if (!record.motor_id.has_value())
    {
      return false;
    }

    if (*record.motor_id < 0 ||
        *record.motor_id > 65535)
    {
      return false;
    }

    const auto motor_id =
      static_cast<std::uint16_t>(
        *record.motor_id);

    if (!backend_.has_motor(
      *record.bus_name,
      motor_id))
    {
      return false;
    }

    return
      backend_.joint_for_address(
        *record.bus_name,
        motor_id) ==
      record.joint_name;
  }


  [[nodiscard]]
  std::optional<int> infer_sample_sign(
    const DirectionCalibrationSample & sample) const noexcept
  {
    if (!std::isfinite(
      sample.reference_delta_rad))
    {
      return std::nullopt;
    }

    if (!std::isfinite(
      sample.motor_delta_rad))
    {
      return std::nullopt;
    }

    if (std::abs(
      sample.reference_delta_rad) <
      config_.minimum_reference_delta_rad)
    {
      return std::nullopt;
    }

    if (std::abs(
      sample.motor_delta_rad) <
      config_.minimum_motor_delta_rad)
    {
      return std::nullopt;
    }

    const double product =
      sample.reference_delta_rad *
      sample.motor_delta_rad;

    return
      product > 0.0 ?
      std::optional<int>{1} :
      std::optional<int>{-1};
  }


  DirectionCalibrationResult calibrate(
    CalibrationRecord & record,
    const std::vector<DirectionCalibrationSample> & samples)
  {
    DirectionCalibrationResult result;

    if (!joint_is_command_joint(
      record.joint_name))
    {
      result.reason =
        "joint is not a calibration command joint";

      return result;
    }


    if (record.calibration_state !=
      CalibrationState::MAPPED)
    {
      result.reason =
        "record state must be MAPPED";

      return result;
    }


    if (record.mapping_status !=
      MappingStatus::MAPPED)
    {
      result.reason =
        "mapping_status must be MAPPED";

      return result;
    }


    if (record.direction_sign.has_value())
    {
      result.reason =
        "direction_sign is already calibrated";

      return result;
    }


    if (!mapping_identity_valid(record))
    {
      result.reason =
        "mapped motor identity is invalid";

      return result;
    }


    if (samples.size() <
      config_.minimum_sample_count)
    {
      result.reason =
        "insufficient direction calibration samples";

      return result;
    }


    std::optional<int> consensus;


    for (const auto & sample : samples)
    {
      const auto inferred =
        infer_sample_sign(sample);

      if (!inferred.has_value())
      {
        result.reason =
          "invalid or insufficient displacement sample";

        return result;
      }


      if (!consensus.has_value())
      {
        consensus =
          inferred;
      }
      else if (*consensus != *inferred)
      {
        result.reason =
          "inconsistent direction observations";

        return result;
      }


      ++result.accepted_sample_count;
    }


    if (!consensus.has_value())
    {
      result.reason =
        "direction sign could not be inferred";

      return result;
    }


    const auto previous_direction =
      record.direction_sign;

    const auto previous_state =
      record.calibration_state;


    record.direction_sign =
      *consensus;


    CalibrationStateMachine machine(record);

    const auto transition =
      machine.transition(
        CalibrationState::
          DIRECTION_CALIBRATED);


    if (!transition.accepted)
    {
      record.direction_sign =
        previous_direction;

      record.calibration_state =
        previous_state;

      result.accepted_sample_count =
        0U;

      result.reason =
        "state-machine transition rejected: " +
        transition.reason;

      return result;
    }


    result.accepted =
      true;

    result.direction_sign =
      *consensus;

    result.reason =
      "direction calibration accepted";

    return result;
  }


private:
  virtual_backend::VirtualDualCanBackend &
    backend_;

  DirectionCalibrationConfig config_;
};

}  // namespace calibration
}  // namespace encos_driver
