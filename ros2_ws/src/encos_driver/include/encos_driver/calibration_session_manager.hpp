#pragma once

#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <optional>
#include <sstream>
#include <string>

#include "encos_driver/calibration_request_validation.hpp"

namespace encos_driver
{
namespace calibration
{

enum class CalibrationSessionState
{
  IDLE,
  ACTIVE,
  END_PENDING_SAVE
};


inline const char *
to_string(
  CalibrationSessionState state)
{
  switch (state)
  {
    case CalibrationSessionState::IDLE:
      return "IDLE";

    case CalibrationSessionState::ACTIVE:
      return "ACTIVE";

    case CalibrationSessionState::
      END_PENDING_SAVE:
      return "END_PENDING_SAVE";
  }

  return "UNKNOWN";
}


struct CalibrationSession
{
  std::string session_id;

  std::string mode;

  std::string selected_joint;

  bool joint_pinned{false};

  bool dirty{false};

  std::uint64_t accepted_mutation_count{
    0U};

  CalibrationSessionState state{
    CalibrationSessionState::IDLE};
};


struct SessionOperationResult
{
  bool accepted{false};

  std::string session_id;

  std::string state;

  bool save_required{false};

  bool closed{false};

  std::string message;
};


class CalibrationSessionManager
{
public:
  CalibrationSessionManager() = default;


  [[nodiscard]]
  bool has_active_session() const noexcept
  {
    return
      session_.has_value() &&
      session_->state !=
        CalibrationSessionState::IDLE;
  }


  [[nodiscard]]
  const std::optional<CalibrationSession> &
  session() const noexcept
  {
    return session_;
  }


  [[nodiscard]]
  CalibrationSessionState
  state() const noexcept
  {
    if (!session_.has_value())
    {
      return
        CalibrationSessionState::IDLE;
    }

    return
      session_->state;
  }


  [[nodiscard]]
  SessionOperationResult
  start_session(
    const StartCalibrationSessionRequestView &
      request)
  {
    const auto syntax =
      CalibrationRequestValidation::
        validate_start_session(
          request);

    if (!syntax.accepted)
    {
      return reject(
        syntax.reason);
    }

    if (has_active_session())
    {
      return reject(
        "another calibration session is already active");
    }

    CalibrationSession next;

    next.session_id =
      generate_session_id();

    next.mode =
      request.requested_mode;

    next.selected_joint =
      request.requested_joint;

    next.joint_pinned =
      !request.requested_joint.empty();

    next.dirty =
      false;

    next.accepted_mutation_count =
      0U;

    next.state =
      CalibrationSessionState::ACTIVE;

    session_ =
      next;

    SessionOperationResult result;

    result.accepted =
      true;

    result.session_id =
      next.session_id;

    result.state =
      to_string(
        next.state);

    result.message =
      "calibration session started";

    return result;
  }


  [[nodiscard]]
  bool owns_session(
    const std::string & session_id) const
  {
    if (!has_active_session())
    {
      return false;
    }

    return
      session_->session_id ==
      session_id;
  }


  [[nodiscard]]
  bool joint_allowed(
    const std::string & session_id,
    const std::string & joint_name) const
  {
    if (!owns_session(
      session_id))
    {
      return false;
    }

    if (
      session_->state !=
      CalibrationSessionState::ACTIVE)
    {
      return false;
    }

    if (
      !CalibrationRequestValidation::
        joint_is_command_joint(
          joint_name))
    {
      return false;
    }

    if (!session_->joint_pinned)
    {
      return true;
    }

    return
      session_->selected_joint ==
      joint_name;
  }


  [[nodiscard]]
  bool request_allowed(
    const std::string & session_id) const
  {
    return
      owns_session(
        session_id) &&
      session_->state ==
        CalibrationSessionState::ACTIVE;
  }


  [[nodiscard]]
  SessionOperationResult
  mark_dirty(
    const std::string & session_id)
  {
    if (!request_allowed(
      session_id))
    {
      return reject(
        "active matching session required");
    }

    session_->dirty =
      true;

    ++session_->
      accepted_mutation_count;

    return current_result(
      true,
      "session marked dirty");
  }


  [[nodiscard]]
  SessionOperationResult
  mark_clean_after_save(
    const std::string & session_id)
  {
    if (!owns_session(
      session_id))
    {
      return reject(
        "active matching session required");
    }

    if (
      session_->state ==
      CalibrationSessionState::
        END_PENDING_SAVE)
    {
      session_->dirty =
        false;

      return close_current(
        "session saved and closed");
    }

    if (
      session_->state !=
      CalibrationSessionState::ACTIVE)
    {
      return reject(
        "session is not active");
    }

    session_->dirty =
      false;

    return current_result(
      true,
      "session marked clean after save");
  }


  [[nodiscard]]
  SessionOperationResult
  end_session(
    const EndCalibrationSessionRequestView &
      request)
  {
    const auto syntax =
      CalibrationRequestValidation::
        validate_end_session(
          request);

    if (!syntax.accepted)
    {
      return reject(
        syntax.reason);
    }

    if (!owns_session(
      request.session_id))
    {
      return reject(
        "foreign or stale session_id");
    }

    if (
      session_->state !=
      CalibrationSessionState::ACTIVE)
    {
      return reject(
        "session is not in ACTIVE state");
    }

    if (
      session_->dirty &&
      request.save_before_close)
    {
      session_->state =
        CalibrationSessionState::
          END_PENDING_SAVE;

      SessionOperationResult result =
        current_result(
          true,
          "save required before session can close");

      result.save_required =
        true;

      return result;
    }

    return close_current(
      session_->dirty ?
      "session closed with unsaved changes by explicit request" :
      "clean session closed");
  }


  [[nodiscard]]
  SessionOperationResult
  complete_pending_save(
    const std::string & session_id,
    bool save_succeeded)
  {
    if (!owns_session(
      session_id))
    {
      return reject(
        "foreign or stale session_id");
    }

    if (
      session_->state !=
      CalibrationSessionState::
        END_PENDING_SAVE)
    {
      return reject(
        "session is not waiting for save completion");
    }

    if (!save_succeeded)
    {
      session_->state =
        CalibrationSessionState::ACTIVE;

      SessionOperationResult result =
        current_result(
          false,
          "save failed; session returned to ACTIVE");

      result.save_required =
        true;

      return result;
    }

    session_->dirty =
      false;

    return close_current(
      "save succeeded; session closed");
  }


  [[nodiscard]]
  SessionOperationResult
  abort_session(
    const std::string & session_id)
  {
    if (!owns_session(
      session_id))
    {
      return reject(
        "foreign or stale session_id");
    }

    return close_current(
      "session aborted");
  }


private:
  [[nodiscard]]
  std::string generate_session_id()
  {
    ++sequence_;

    std::ostringstream stream;

    stream
      << "cal_session_"
      << std::setw(6)
      << std::setfill('0')
      << sequence_;

    return stream.str();
  }


  [[nodiscard]]
  SessionOperationResult
  current_result(
    bool accepted,
    const std::string & message) const
  {
    SessionOperationResult result;

    result.accepted =
      accepted;

    result.message =
      message;

    if (session_.has_value())
    {
      result.session_id =
        session_->session_id;

      result.state =
        to_string(
          session_->state);
    }
    else
    {
      result.state =
        "IDLE";
    }

    return result;
  }


  [[nodiscard]]
  SessionOperationResult
  close_current(
    const std::string & message)
  {
    SessionOperationResult result;

    result.accepted =
      true;

    result.closed =
      true;

    result.message =
      message;

    if (session_.has_value())
    {
      result.session_id =
        session_->session_id;
    }

    result.state =
      "IDLE";

    session_.reset();

    return result;
  }


  [[nodiscard]]
  static SessionOperationResult
  reject(
    const std::string & message)
  {
    SessionOperationResult result;

    result.accepted =
      false;

    result.message =
      message;

    return result;
  }


  std::optional<CalibrationSession>
    session_;

  std::uint64_t sequence_{0U};
};

}  // namespace calibration
}  // namespace encos_driver
