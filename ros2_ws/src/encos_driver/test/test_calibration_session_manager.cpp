#include <iostream>
#include <set>
#include <string>

#include "encos_driver/calibration_session_manager.hpp"

using encos_driver::calibration::
  CalibrationSessionManager;
using encos_driver::calibration::
  CalibrationSessionState;
using encos_driver::calibration::
  EndCalibrationSessionRequestView;
using encos_driver::calibration::
  StartCalibrationSessionRequestView;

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

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.22 — CALIBRATION SESSION MANAGER TEST\n"
    << "============================================================\n";


  CalibrationSessionManager manager;


  check(
    !manager.has_active_session(),
    "initial manager has no active session");


  check(
    manager.state() ==
      CalibrationSessionState::IDLE,
    "initial state = IDLE");


  const auto start =
    manager.start_session(
      StartCalibrationSessionRequestView{
        "VIRTUAL",
        "left_hip_pitch_joint"
      });


  check(
    start.accepted,
    "valid pinned VIRTUAL session starts");


  check(
    manager.has_active_session(),
    "manager reports active session");


  check(
    manager.state() ==
      CalibrationSessionState::ACTIVE,
    "session state = ACTIVE");


  check(
    !start.session_id.empty(),
    "manager generated non-empty session ID");


  check(
    start.session_id.rfind(
      "cal_session_",
      0U) == 0U,
    "generated session ID uses canonical prefix");


  check(
    manager.session().has_value() &&
    manager.session()->joint_pinned,
    "requested joint creates pinned session");


  check(
    manager.joint_allowed(
      start.session_id,
      "left_hip_pitch_joint"),
    "pinned session accepts selected joint");


  check(
    !manager.joint_allowed(
      start.session_id,
      "right_hip_pitch_joint"),
    "pinned session rejects different command joint");


  check(
    !manager.joint_allowed(
      start.session_id,
      "left_wrist_yaw_joint"),
    "pinned session rejects state-only wrist");


  check(
    !manager.joint_allowed(
      "foreign_session",
      "left_hip_pitch_joint"),
    "foreign session ID rejected");


  const auto concurrent =
    manager.start_session(
      StartCalibrationSessionRequestView{
        "VIRTUAL",
        ""
      });


  check(
    !concurrent.accepted,
    "concurrent second session rejected");


  const auto dirty =
    manager.mark_dirty(
      start.session_id);


  check(
    dirty.accepted,
    "active session can be marked dirty");


  check(
    manager.session().has_value() &&
    manager.session()->dirty,
    "dirty flag stored");


  check(
    manager.session().has_value() &&
    manager.session()->
      accepted_mutation_count == 1U,
    "accepted mutation counter increments");


  const auto end_pending =
    manager.end_session(
      EndCalibrationSessionRequestView{
        start.session_id,
        true
      });


  check(
    end_pending.accepted,
    "dirty session accepts save-before-close request");


  check(
    end_pending.save_required,
    "dirty session reports save required");


  check(
    !end_pending.closed,
    "dirty session does not close before save result");


  check(
    manager.state() ==
      CalibrationSessionState::
        END_PENDING_SAVE,
    "dirty session enters END_PENDING_SAVE");


  check(
    !manager.request_allowed(
      start.session_id),
    "normal requests blocked while END_PENDING_SAVE");


  const auto save_failed =
    manager.complete_pending_save(
      start.session_id,
      false);


  check(
    !save_failed.accepted,
    "failed save reports incomplete close");


  check(
    manager.state() ==
      CalibrationSessionState::ACTIVE,
    "failed save returns session to ACTIVE");


  check(
    manager.session().has_value() &&
    manager.session()->dirty,
    "failed save keeps dirty flag");


  const auto end_pending_again =
    manager.end_session(
      EndCalibrationSessionRequestView{
        start.session_id,
        true
      });


  check(
    end_pending_again.accepted &&
    end_pending_again.save_required,
    "session can request save-before-close again");


  const auto save_succeeded =
    manager.complete_pending_save(
      start.session_id,
      true);


  check(
    save_succeeded.accepted,
    "successful pending save accepted");


  check(
    save_succeeded.closed,
    "successful save closes session");


  check(
    !manager.has_active_session(),
    "manager returns to no active session after close");


  check(
    manager.state() ==
      CalibrationSessionState::IDLE,
    "manager returns to IDLE");


  check(
    !manager.request_allowed(
      start.session_id),
    "closed session ID becomes stale");


  const auto unbound =
    manager.start_session(
      StartCalibrationSessionRequestView{
        "VIRTUAL",
        ""
      });


  check(
    unbound.accepted,
    "unbound VIRTUAL session starts");


  check(
    manager.session().has_value() &&
    !manager.session()->joint_pinned,
    "empty requested joint creates unbound session");


  check(
    manager.joint_allowed(
      unbound.session_id,
      "left_knee_joint"),
    "unbound session accepts left command joint");


  check(
    manager.joint_allowed(
      unbound.session_id,
      "right_knee_joint"),
    "unbound session accepts right command joint");


  check(
    !manager.joint_allowed(
      unbound.session_id,
      "right_wrist_yaw_joint"),
    "unbound session still rejects state-only wrist");


  const auto clean_end =
    manager.end_session(
      EndCalibrationSessionRequestView{
        unbound.session_id,
        true
      });


  check(
    clean_end.accepted &&
    clean_end.closed &&
    !clean_end.save_required,
    "clean session closes immediately even when save-before-close requested");


  const auto hardware =
    manager.start_session(
      StartCalibrationSessionRequestView{
        "HARDWARE",
        "right_knee_joint"
      });


  check(
    hardware.accepted,
    "HARDWARE session mode accepted as session label");


  check(
    manager.session().has_value() &&
    manager.session()->mode ==
      "HARDWARE",
    "HARDWARE mode stored");


  check(
    manager.session().has_value() &&
    !manager.session()->dirty,
    "new HARDWARE session begins clean");


  const auto dirty_hardware =
    manager.mark_dirty(
      hardware.session_id);


  check(
    dirty_hardware.accepted,
    "HARDWARE-labeled session can track dirty state");


  const auto explicit_unsaved_close =
    manager.end_session(
      EndCalibrationSessionRequestView{
        hardware.session_id,
        false
      });


  check(
    explicit_unsaved_close.accepted &&
    explicit_unsaved_close.closed,
    "dirty session can explicitly close without save");


  const auto session_a =
    manager.start_session(
      StartCalibrationSessionRequestView{
        "VIRTUAL",
        ""
      });


  check(
    session_a.accepted,
    "session A starts");


  const std::string id_a =
    session_a.session_id;


  const auto abort_a =
    manager.abort_session(
      id_a);


  check(
    abort_a.accepted &&
    abort_a.closed,
    "session A abort succeeds");


  const auto session_b =
    manager.start_session(
      StartCalibrationSessionRequestView{
        "VIRTUAL",
        ""
      });


  check(
    session_b.accepted,
    "session B starts after A closes");


  check(
    session_b.session_id !=
      id_a,
    "session IDs are not reused");


  check(
    !manager.owns_session(
      id_a),
    "old session A ID is stale");


  check(
    manager.owns_session(
      session_b.session_id),
    "new session B owns manager");


  const auto clean_after_save =
    manager.mark_clean_after_save(
      session_b.session_id);


  check(
    clean_after_save.accepted,
    "mark_clean_after_save accepted on active session");


  check(
    manager.session().has_value() &&
    !manager.session()->dirty,
    "mark_clean_after_save leaves active session clean");


  const auto foreign_abort =
    manager.abort_session(
      id_a);


  check(
    !foreign_abort.accepted,
    "stale session cannot abort active session");


  const auto abort_b =
    manager.abort_session(
      session_b.session_id);


  check(
    abort_b.accepted,
    "active session B abort succeeds");


  std::set<std::string>
    generated_ids;


  bool id_generation_ok =
    true;


  for (int i = 0; i < 25; ++i)
  {
    const auto cycle =
      manager.start_session(
        StartCalibrationSessionRequestView{
          "VIRTUAL",
          ""
        });

    if (!cycle.accepted)
    {
      id_generation_ok =
        false;

      break;
    }

    if (!generated_ids.insert(
      cycle.session_id).second)
    {
      id_generation_ok =
        false;

      break;
    }

    const auto close =
      manager.abort_session(
        cycle.session_id);

    if (!close.accepted)
    {
      id_generation_ok =
        false;

      break;
    }
  }


  check(
    id_generation_ok &&
    generated_ids.size() == 25U,
    "25 sequential sessions receive unique process-local IDs");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.22 CALIBRATION SESSION MANAGER: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.22 CALIBRATION SESSION MANAGER: PASS\n"
    << "============================================================\n";


  return 0;
}
