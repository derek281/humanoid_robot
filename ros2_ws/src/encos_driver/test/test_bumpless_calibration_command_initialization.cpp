#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <random>
#include <string>
#include <vector>

#include "encos_driver/bumpless_calibration_command_initialization.hpp"

using encos_driver::calibration::
  BumplessCalibrationCommandInitialization;
using encos_driver::calibration::
  JointStateSnapshotView;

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


JointStateSnapshotView
make_snapshot()
{
  JointStateSnapshotView snapshot;

  const auto & names =
    BumplessCalibrationCommandInitialization::
      state_joint_order();

  snapshot.names.assign(
    names.begin(),
    names.end());

  snapshot.positions.reserve(
    names.size());

  for (
    std::size_t i = 0U;
    i < names.size();
    ++i)
  {
    snapshot.positions.push_back(
      -0.60 +
      0.05 *
      static_cast<double>(i));
  }

  return snapshot;
}


double position_for(
  const JointStateSnapshotView & snapshot,
  const std::string & joint_name)
{
  for (
    std::size_t i = 0U;
    i < snapshot.names.size();
    ++i)
  {
    if (
      snapshot.names[i] ==
      joint_name)
    {
      return snapshot.positions[i];
    }
  }

  return
    std::numeric_limits<double>::
      quiet_NaN();
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.24 — BUMPLESS CALIBRATION COMMAND INITIALIZATION TEST\n"
    << "============================================================\n";


  check(
    BumplessCalibrationCommandInitialization::
      state_joint_order().size() == 25U,
    "state-joint contract count = 25");


  check(
    BumplessCalibrationCommandInitialization::
      command_joint_order().size() == 23U,
    "command-joint contract count = 23");


  check(
    BumplessCalibrationCommandInitialization::
      is_state_only_joint(
        "left_wrist_yaw_joint"),
    "left wrist yaw recognized as state-only");


  check(
    BumplessCalibrationCommandInitialization::
      is_state_only_joint(
        "right_wrist_yaw_joint"),
    "right wrist yaw recognized as state-only");


  check(
    !BumplessCalibrationCommandInitialization::
      is_command_joint(
        "left_wrist_yaw_joint"),
    "left wrist yaw excluded from command set");


  check(
    !BumplessCalibrationCommandInitialization::
      is_command_joint(
        "right_wrist_yaw_joint"),
    "right wrist yaw excluded from command set");


  auto snapshot =
    make_snapshot();


  const auto reference =
    BumplessCalibrationCommandInitialization::
      initialize(
        snapshot);


  check(
    reference.accepted,
    "canonical 25-state snapshot accepted");


  check(
    BumplessCalibrationCommandInitialization::
      invariant_holds(
        snapshot,
        reference),
    "q_ref=q_actual invariant holds for all 23 command joints");


  bool command_order_ok =
    true;


  for (
    std::size_t i = 0U;
    i <
      BumplessCalibrationCommandInitialization::
        kCommandJointCount;
    ++i)
  {
    if (
      reference.joint_names[i] !=
      BumplessCalibrationCommandInitialization::
        command_joint_order()[i])
    {
      command_order_ok =
        false;

      break;
    }
  }


  check(
    command_order_ok,
    "output order exactly matches canonical 23-joint command order");


  bool exact_position_copy_ok =
    true;


  for (
    std::size_t i = 0U;
    i <
      BumplessCalibrationCommandInitialization::
        kCommandJointCount;
    ++i)
  {
    const double expected =
      position_for(
        snapshot,
        reference.joint_names[i]);

    if (
      !std::isfinite(expected) ||
      reference.q_ref[i] !=
        expected)
    {
      exact_position_copy_ok =
        false;

      break;
    }
  }


  check(
    exact_position_copy_ok,
    "all 23 q_ref values are exact measured q_actual copies");


  bool zero_derivatives =
    true;


  for (
    std::size_t i = 0U;
    i <
      BumplessCalibrationCommandInitialization::
        kCommandJointCount;
    ++i)
  {
    if (
      reference.qdot_ref[i] !=
        0.0 ||
      reference.qddot_ref[i] !=
        0.0)
    {
      zero_derivatives =
        false;

      break;
    }
  }


  check(
    zero_derivatives,
    "qdot_ref and qddot_ref initialize to zero");


  // Prove incoming JointState ordering is irrelevant.
  auto shuffled =
    snapshot;

  std::mt19937 generator(
    123456U);

  std::vector<std::size_t>
    indices(
      shuffled.names.size());

  for (
    std::size_t i = 0U;
    i < indices.size();
    ++i)
  {
    indices[i] =
      i;
  }

  std::shuffle(
    indices.begin(),
    indices.end(),
    generator);

  JointStateSnapshotView reordered;

  for (const auto index :
    indices)
  {
    reordered.names.push_back(
      shuffled.names[index]);

    reordered.positions.push_back(
      shuffled.positions[index]);
  }


  const auto reordered_reference =
    BumplessCalibrationCommandInitialization::
      initialize(
        reordered);


  check(
    reordered_reference.accepted,
    "arbitrarily reordered joint-state snapshot accepted");


  bool order_independent =
    reordered_reference.accepted;


  if (order_independent)
  {
    for (
      std::size_t i = 0U;
      i <
        BumplessCalibrationCommandInitialization::
          kCommandJointCount;
      ++i)
    {
      if (
        reordered_reference.q_ref[i] !=
          reference.q_ref[i] ||
        reordered_reference.joint_names[i] !=
          reference.joint_names[i])
      {
        order_independent =
          false;

        break;
      }
    }
  }


  check(
    order_independent,
    "name-based mapping is independent of incoming array order");


  auto length_mismatch =
    snapshot;

  length_mismatch.positions.pop_back();


  check(
    !BumplessCalibrationCommandInitialization::
      initialize(
        length_mismatch).accepted,
    "names/positions length mismatch rejected");


  auto too_short =
    snapshot;

  too_short.names.pop_back();

  too_short.positions.pop_back();


  check(
    !BumplessCalibrationCommandInitialization::
      initialize(
        too_short).accepted,
    "24-joint snapshot rejected");


  auto duplicate =
    snapshot;

  duplicate.names[1] =
    duplicate.names[0];


  check(
    !BumplessCalibrationCommandInitialization::
      initialize(
        duplicate).accepted,
    "duplicate joint name rejected");


  auto unknown =
    snapshot;

  unknown.names[0] =
    "unknown_joint";


  check(
    !BumplessCalibrationCommandInitialization::
      initialize(
        unknown).accepted,
    "unknown joint name rejected");


  auto nan_command =
    snapshot;

  for (
    std::size_t i = 0U;
    i < nan_command.names.size();
    ++i)
  {
    if (
      nan_command.names[i] ==
      "left_knee_joint")
    {
      nan_command.positions[i] =
        std::numeric_limits<double>::
          quiet_NaN();

      break;
    }
  }


  check(
    !BumplessCalibrationCommandInitialization::
      initialize(
        nan_command).accepted,
    "non-finite command-joint position rejected");


  auto nan_wrist =
    snapshot;

  for (
    std::size_t i = 0U;
    i < nan_wrist.names.size();
    ++i)
  {
    if (
      nan_wrist.names[i] ==
      "left_wrist_yaw_joint")
    {
      nan_wrist.positions[i] =
        std::numeric_limits<double>::
          infinity();

      break;
    }
  }


  check(
    !BumplessCalibrationCommandInitialization::
      initialize(
        nan_wrist).accepted,
    "non-finite state-only wrist position rejected from complete state snapshot");


  // Ensure no implicit selected-joint offset/delta is inserted.
  bool no_joint_changed =
    true;


  for (
    std::size_t i = 0U;
    i <
      BumplessCalibrationCommandInitialization::
        kCommandJointCount;
    ++i)
  {
    const double expected =
      position_for(
        snapshot,
        reference.joint_names[i]);

    if (
      reference.q_ref[i] !=
      expected)
    {
      no_joint_changed =
        false;

      break;
    }
  }


  check(
    no_joint_changed,
    "no selected-joint delta is applied in Layer 09-10.24");


  // Repeat with a clearly non-zero/non-symmetric pose to prove
  // the initializer does not substitute zero or nominal pose.
  JointStateSnapshotView nonzero =
    make_snapshot();


  for (
    std::size_t i = 0U;
    i < nonzero.positions.size();
    ++i)
  {
    nonzero.positions[i] =
      0.123 +
      0.017 *
      static_cast<double>(i);
  }


  const auto nonzero_reference =
    BumplessCalibrationCommandInitialization::
      initialize(
        nonzero);


  check(
    nonzero_reference.accepted,
    "non-zero measured pose accepted");


  check(
    BumplessCalibrationCommandInitialization::
      invariant_holds(
        nonzero,
        nonzero_reference),
    "non-zero pose copied without zero/nominal substitution");


  // 100 randomized ordering trials.
  bool repeated_order_test =
    true;


  for (int trial = 0; trial < 100; ++trial)
  {
    auto trial_indices =
      indices;

    std::shuffle(
      trial_indices.begin(),
      trial_indices.end(),
      generator);

    JointStateSnapshotView trial_snapshot;

    for (const auto index :
      trial_indices)
    {
      trial_snapshot.names.push_back(
        snapshot.names[index]);

      trial_snapshot.positions.push_back(
        snapshot.positions[index]);
    }

    const auto trial_reference =
      BumplessCalibrationCommandInitialization::
        initialize(
          trial_snapshot);

    if (
      !trial_reference.accepted ||
      !BumplessCalibrationCommandInitialization::
        invariant_holds(
          trial_snapshot,
          trial_reference))
    {
      repeated_order_test =
        false;

      break;
    }
  }


  check(
    repeated_order_test,
    "100 randomized input orders preserve q_ref=q_actual");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.24 BUMPLESS CALIBRATION COMMAND INITIALIZATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.24 BUMPLESS CALIBRATION COMMAND INITIALIZATION: PASS\n"
    << "============================================================\n";


  return 0;
}
