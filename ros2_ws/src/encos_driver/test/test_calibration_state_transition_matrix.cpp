#include <iostream>
#include <vector>

#include "encos_driver/calibration_record.hpp"
#include "encos_driver/calibration_state_machine.hpp"

using encos_driver::calibration::CalibrationState;
using encos_driver::calibration::CalibrationStateMachine;
using encos_driver::calibration::to_string;


int main()
{
  const std::vector<CalibrationState> states = {

    CalibrationState::UNINITIALIZED,
    CalibrationState::NOT_MAPPED,
    CalibrationState::MAPPED,
    CalibrationState::DIRECTION_CALIBRATED,
    CalibrationState::ZERO_CALIBRATED,
    CalibrationState::MIN_LIMIT_CALIBRATED,
    CalibrationState::MAX_LIMIT_CALIBRATED,
    CalibrationState::VALIDATED,
    CalibrationState::VERIFIED,
    CalibrationState::ERROR,
  };


  int normal_forward_count =
    0;

  int error_transition_count =
    0;

  int rejected_count =
    0;

  int failures =
    0;


  for (const auto from : states) {

    for (const auto to : states) {

      const bool legal =
        CalibrationStateMachine::
          is_legal_transition(
            from,
            to);


      if (legal) {

        if (
          to ==
          CalibrationState::ERROR)
        {
          ++error_transition_count;
        }
        else
        {
          ++normal_forward_count;
        }

      }
      else
      {
        ++rejected_count;
      }
    }
  }


  std::cout
    << "Normal forward transitions: "
    << normal_forward_count
    << '\n';

  std::cout
    << "ERROR transitions:         "
    << error_transition_count
    << '\n';

  std::cout
    << "Rejected transitions:      "
    << rejected_count
    << '\n';


  if (
    normal_forward_count != 8)
  {
    std::cout
      << "FAIL: expected 8 normal forward transitions\n";

    ++failures;
  }
  else
  {
    std::cout
      << "PASS: exactly 8 normal forward transitions\n";
  }


  if (
    error_transition_count != 9)
  {
    std::cout
      << "FAIL: expected 9 transitions to ERROR\n";

    ++failures;
  }
  else
  {
    std::cout
      << "PASS: ERROR reachable from all 9 non-error states\n";
  }


  if (
    CalibrationStateMachine::
      is_legal_transition(
        CalibrationState::NOT_MAPPED,
        CalibrationState::ZERO_CALIBRATED))
  {
    std::cout
      << "FAIL: NOT_MAPPED -> ZERO_CALIBRATED accepted\n";

    ++failures;
  }
  else
  {
    std::cout
      << "PASS: NOT_MAPPED -> ZERO_CALIBRATED rejected\n";
  }


  if (
    CalibrationStateMachine::
      is_legal_transition(
        CalibrationState::MAPPED,
        CalibrationState::VERIFIED))
  {
    std::cout
      << "FAIL: MAPPED -> VERIFIED accepted\n";

    ++failures;
  }
  else
  {
    std::cout
      << "PASS: MAPPED -> VERIFIED rejected\n";
  }


  if (
    CalibrationStateMachine::
      is_legal_transition(
        CalibrationState::VERIFIED,
        CalibrationState::VALIDATED))
  {
    std::cout
      << "FAIL: VERIFIED -> VALIDATED accepted\n";

    ++failures;
  }
  else
  {
    std::cout
      << "PASS: backward transition rejected\n";
  }


  if (
    CalibrationStateMachine::
      is_legal_transition(
        CalibrationState::ERROR,
        CalibrationState::MAPPED))
  {
    std::cout
      << "FAIL: ERROR -> MAPPED accepted\n";

    ++failures;
  }
  else
  {
    std::cout
      << "PASS: ERROR has no normal outgoing transition\n";
  }


  if (failures != 0)
  {
    std::cout
      << "LAYER 09-10.05 MATRIX TEST: FAIL\n";

    return 1;
  }


  std::cout
    << "LAYER 09-10.05 MATRIX TEST: PASS\n";


  return 0;
}
