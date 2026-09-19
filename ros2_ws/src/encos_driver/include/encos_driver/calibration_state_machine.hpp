#pragma once

#include <cmath>
#include <string>

#include "encos_driver/calibration_record.hpp"

namespace encos_driver
{
namespace calibration
{

struct TransitionResult
{
  bool accepted{false};

  CalibrationState from{
    CalibrationState::UNINITIALIZED};

  CalibrationState to{
    CalibrationState::UNINITIALIZED};

  std::string reason;
};


class CalibrationStateMachine
{
public:

  explicit CalibrationStateMachine(
    CalibrationRecord & record)
  : record_(record)
  {
  }


  [[nodiscard]]
  CalibrationState state() const noexcept
  {
    return record_.calibration_state;
  }


  [[nodiscard]]
  static bool is_legal_transition(
    CalibrationState from,
    CalibrationState to) noexcept
  {
    if (
      to == CalibrationState::ERROR &&
      from != CalibrationState::ERROR)
    {
      return true;
    }

    switch (from) {

      case CalibrationState::UNINITIALIZED:
        return
          to == CalibrationState::NOT_MAPPED;

      case CalibrationState::NOT_MAPPED:
        return
          to == CalibrationState::MAPPED;

      case CalibrationState::MAPPED:
        return
          to ==
          CalibrationState::DIRECTION_CALIBRATED;

      case CalibrationState::DIRECTION_CALIBRATED:
        return
          to ==
          CalibrationState::ZERO_CALIBRATED;

      case CalibrationState::ZERO_CALIBRATED:
        return
          to ==
          CalibrationState::MIN_LIMIT_CALIBRATED;

      case CalibrationState::MIN_LIMIT_CALIBRATED:
        return
          to ==
          CalibrationState::MAX_LIMIT_CALIBRATED;

      case CalibrationState::MAX_LIMIT_CALIBRATED:
        return
          to ==
          CalibrationState::VALIDATED;

      case CalibrationState::VALIDATED:
        return
          to ==
          CalibrationState::VERIFIED;

      case CalibrationState::VERIFIED:
        return false;

      case CalibrationState::ERROR:
        return false;
    }

    return false;
  }


  [[nodiscard]]
  bool can_transition(
    CalibrationState target) const noexcept
  {
    if (
      !is_legal_transition(
        record_.calibration_state,
        target))
    {
      return false;
    }

    return guard_satisfied(
      target);
  }


  [[nodiscard]]
  TransitionResult transition(
    CalibrationState target)
  {
    const auto previous =
      record_.calibration_state;

    TransitionResult result;

    result.from =
      previous;

    result.to =
      target;

    if (
      !is_legal_transition(
        previous,
        target))
    {
      result.reason =
        std::string(
          "illegal transition: ") +
        to_string(previous) +
        " -> " +
        to_string(target);

      return result;
    }

    if (
      !guard_satisfied(
        target))
    {
      result.reason =
        std::string(
          "transition guard failed: ") +
        to_string(previous) +
        " -> " +
        to_string(target);

      return result;
    }

    record_.calibration_state =
      target;

    apply_state_side_effects(
      target);

    result.accepted =
      true;

    result.reason =
      std::string(
        "accepted: ") +
      to_string(previous) +
      " -> " +
      to_string(target);

    return result;
  }


  [[nodiscard]]
  TransitionResult enter_error(
    const std::string & reason)
  {
    const auto previous =
      record_.calibration_state;

    TransitionResult result;

    result.from =
      previous;

    result.to =
      CalibrationState::ERROR;

    if (
      previous ==
      CalibrationState::ERROR)
    {
      result.reason =
        "state already ERROR";

      return result;
    }

    record_.calibration_state =
      CalibrationState::ERROR;

    record_.validation_state =
      ValidationState::INVALID;

    record_.verification_state =
      VerificationState::FAILED;

    result.accepted =
      true;

    result.reason =
      reason;

    return result;
  }


  void reset_to_not_mapped()
  {
    record_.calibration_state =
      CalibrationState::NOT_MAPPED;

    record_.mapping_status =
      MappingStatus::UNMAPPED;

    record_.bus_name.reset();
    record_.motor_id.reset();

    record_.direction_sign.reset();

    record_.encoder_zero.reset();
    record_.ros_zero.reset();
    record_.zero_offset.reset();

    record_.mechanical_min.reset();
    record_.mechanical_max.reset();

    record_.operating_min.reset();
    record_.operating_max.reset();

    record_.validation_state =
      ValidationState::NOT_VALIDATED;

    record_.verification_state =
      VerificationState::NOT_VERIFIED;

    record_.timestamp.reset();
  }


private:

  [[nodiscard]]
  bool guard_satisfied(
    CalibrationState target) const noexcept
  {
    switch (target) {

      case CalibrationState::UNINITIALIZED:
        return false;


      case CalibrationState::NOT_MAPPED:
        return true;


      case CalibrationState::MAPPED:
        return
          record_.mapping_complete();


      case CalibrationState::DIRECTION_CALIBRATED:
        return
          record_.direction_known();


      case CalibrationState::ZERO_CALIBRATED:
        return
          record_.zero_known();


      case CalibrationState::MIN_LIMIT_CALIBRATED:
        return
          record_.mechanical_min.has_value() &&
          std::isfinite(
            *record_.mechanical_min);


      case CalibrationState::MAX_LIMIT_CALIBRATED:
        return
          record_.mechanical_limits_valid();


      case CalibrationState::VALIDATED:
        return
          record_.mechanical_limits_valid() &&
          record_.operating_limits_valid();


      case CalibrationState::VERIFIED:
        return
          record_.validation_state ==
            ValidationState::VALID &&
          (
            record_.verification_state ==
              VerificationState::VIRTUAL_VERIFIED ||
            record_.verification_state ==
              VerificationState::HARDWARE_VERIFIED
          );


      case CalibrationState::ERROR:
        return true;
    }

    return false;
  }


  void apply_state_side_effects(
    CalibrationState target)
  {
    switch (target) {

      case CalibrationState::UNINITIALIZED:
      case CalibrationState::NOT_MAPPED:
      case CalibrationState::MAPPED:
      case CalibrationState::DIRECTION_CALIBRATED:
      case CalibrationState::ZERO_CALIBRATED:
      case CalibrationState::MIN_LIMIT_CALIBRATED:
      case CalibrationState::MAX_LIMIT_CALIBRATED:

        record_.validation_state =
          ValidationState::NOT_VALIDATED;

        record_.verification_state =
          VerificationState::NOT_VERIFIED;

        break;


      case CalibrationState::VALIDATED:

        record_.validation_state =
          ValidationState::VALID;

        record_.verification_state =
          VerificationState::NOT_VERIFIED;

        break;


      case CalibrationState::VERIFIED:

        record_.validation_state =
          ValidationState::VALID;

        break;


      case CalibrationState::ERROR:

        record_.validation_state =
          ValidationState::INVALID;

        record_.verification_state =
          VerificationState::FAILED;

        break;
    }
  }


  CalibrationRecord & record_;
};

}  // namespace calibration
}  // namespace encos_driver
