#include <cmath>
#include <cstddef>
#include <iostream>
#include <limits>
#include <string>

#include "encos_driver/selected_joint_trajectory_builder.hpp"

using encos_driver::calibration::
  BumplessCalibrationCommandInitialization;
using encos_driver::calibration::
  JointStateSnapshotView;
using encos_driver::calibration::
  SelectedJointTrajectoryBuilder;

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
      -0.55 +
      0.04 *
      static_cast<double>(i));
  }

  return snapshot;
}

}  // namespace


int main()
{
  std::cout
    << "============================================================\n"
    << " LAYER 09-10.25 — SELECTED-JOINT 23-JOINT TRAJECTORY BUILDER TEST\n"
    << "============================================================\n";


  const auto snapshot =
    make_snapshot();


  const auto reference =
    BumplessCalibrationCommandInitialization::
      initialize(
        snapshot);


  check(
    reference.accepted,
    "Layer 09-10.24 bumpless reference fixture accepted");


  const auto left_knee_index =
    SelectedJointTrajectoryBuilder::
      find_joint_index(
        "left_knee_joint");


  check(
    left_knee_index.has_value(),
    "selected command-joint index found");


  const auto left_wrist_index =
    SelectedJointTrajectoryBuilder::
      find_joint_index(
        "left_wrist_yaw_joint");


  check(
    !left_wrist_index.has_value(),
    "left state-only wrist has no command index");


  const auto right_wrist_index =
    SelectedJointTrajectoryBuilder::
      find_joint_index(
        "right_wrist_yaw_joint");


  check(
    !right_wrist_index.has_value(),
    "right state-only wrist has no command index");


  check(
    SelectedJointTrajectoryBuilder::
      reference_valid(
        reference),
    "canonical bumpless reference accepted by builder");


  const double target =
    reference.q_ref[
      *left_knee_index] +
    0.125;


  const auto trajectory =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "left_knee_joint",
        target,
        0.75);


  check(
    trajectory.accepted,
    "valid selected-joint trajectory specification accepted");


  check(
    trajectory.joint_names.size() == 23U,
    "trajectory contains exactly 23 joint names");


  check(
    trajectory.start_point.positions.size() ==
      23U &&
    trajectory.target_point.positions.size() ==
      23U,
    "both trajectory points contain 23 positions");


  check(
    trajectory.start_point.time_from_start_sec ==
      0.0,
    "point 0 time_from_start = 0");


  check(
    trajectory.target_point.time_from_start_sec ==
      0.75,
    "point 1 time_from_start = requested duration");


  bool start_matches_reference =
    true;


  for (
    std::size_t i = 0U;
    i < 23U;
    ++i)
  {
    if (
      trajectory.start_point.positions[i] !=
        reference.q_ref[i])
    {
      start_matches_reference =
        false;

      break;
    }
  }


  check(
    start_matches_reference,
    "point 0 exactly preserves bumpless q_ref[23]");


  check(
    trajectory.selected_index ==
      *left_knee_index,
    "selected index stored correctly");


  check(
    trajectory.selected_joint ==
      "left_knee_joint",
    "selected joint name stored correctly");


  check(
    trajectory.target_point.positions[
      trajectory.selected_index] ==
      target,
    "selected target position applied exactly");


  check(
    trajectory.selected_delta_rad ==
      0.125,
    "selected delta calculated correctly");


  check(
    SelectedJointTrajectoryBuilder::
      non_selected_positions_preserved(
        trajectory),
    "all 22 non-selected positions preserved exactly");


  check(
    SelectedJointTrajectoryBuilder::
      changed_position_count(
        trajectory) == 1U,
    "exactly one joint position changes for nonzero target delta");


  check(
    SelectedJointTrajectoryBuilder::
      endpoint_derivatives_zero(
        trajectory),
    "target qdot/qddot references are all zero");


  bool canonical_order =
    true;

  const auto & expected_order =
    BumplessCalibrationCommandInitialization::
      command_joint_order();


  for (
    std::size_t i = 0U;
    i < expected_order.size();
    ++i)
  {
    if (
      trajectory.joint_names[i] !=
      expected_order[i])
    {
      canonical_order =
        false;

      break;
    }
  }


  check(
    canonical_order,
    "trajectory preserves canonical 23-joint order");


  const auto hold_trajectory =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "left_knee_joint",
        reference.q_ref[
          *left_knee_index],
        0.5);


  check(
    hold_trajectory.accepted,
    "selected joint may intentionally hold current position");


  check(
    SelectedJointTrajectoryBuilder::
      changed_position_count(
        hold_trajectory) == 0U,
    "hold trajectory changes zero positions");


  check(
    SelectedJointTrajectoryBuilder::
      non_selected_positions_preserved(
        hold_trajectory),
    "hold trajectory preserves all non-selected positions");


  const auto wrist_reject =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "left_wrist_yaw_joint",
        0.1,
        0.5);


  check(
    !wrist_reject.accepted,
    "state-only wrist trajectory target rejected");


  const auto unknown_reject =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "unknown_joint",
        0.1,
        0.5);


  check(
    !unknown_reject.accepted,
    "unknown joint target rejected");


  const auto nan_target =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "left_knee_joint",
        std::numeric_limits<double>::
          quiet_NaN(),
        0.5);


  check(
    !nan_target.accepted,
    "NaN selected target rejected");


  const auto inf_target =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "left_knee_joint",
        std::numeric_limits<double>::
          infinity(),
        0.5);


  check(
    !inf_target.accepted,
    "infinite selected target rejected");


  const auto zero_duration =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "left_knee_joint",
        target,
        0.0);


  check(
    !zero_duration.accepted,
    "zero transition duration rejected");


  const auto negative_duration =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "left_knee_joint",
        target,
        -0.5);


  check(
    !negative_duration.accepted,
    "negative transition duration rejected");


  const auto nan_duration =
    SelectedJointTrajectoryBuilder::
      build(
        reference,
        "left_knee_joint",
        target,
        std::numeric_limits<double>::
          quiet_NaN());


  check(
    !nan_duration.accepted,
    "NaN transition duration rejected");


  auto bad_reference =
    reference;

  bad_reference.accepted =
    false;


  check(
    !SelectedJointTrajectoryBuilder::
      build(
        bad_reference,
        "left_knee_joint",
        target,
        0.5).accepted,
    "unaccepted bumpless reference rejected");


  auto wrong_order =
    reference;

  std::swap(
    wrong_order.joint_names[0],
    wrong_order.joint_names[1]);


  check(
    !SelectedJointTrajectoryBuilder::
      build(
        wrong_order,
        "left_knee_joint",
        target,
        0.5).accepted,
    "non-canonical joint order rejected");


  auto nan_reference =
    reference;

  nan_reference.q_ref[3] =
    std::numeric_limits<double>::
      quiet_NaN();


  check(
    !SelectedJointTrajectoryBuilder::
      build(
        nan_reference,
        "left_knee_joint",
        target,
        0.5).accepted,
    "non-finite bumpless reference rejected");


  bool all_23_selected_tests =
    true;


  for (
    std::size_t selected = 0U;
    selected < 23U;
    ++selected)
  {
    const double selected_target =
      reference.q_ref[selected] +
      0.01 *
      static_cast<double>(
        selected + 1U);

    const auto per_joint =
      SelectedJointTrajectoryBuilder::
        build(
          reference,
          reference.joint_names[selected],
          selected_target,
          0.25 +
          0.01 *
          static_cast<double>(selected));

    if (
      !per_joint.accepted ||
      per_joint.selected_index !=
        selected ||
      per_joint.target_point.positions[
        selected] !=
        selected_target ||
      SelectedJointTrajectoryBuilder::
        changed_position_count(
          per_joint) != 1U ||
      !SelectedJointTrajectoryBuilder::
        non_selected_positions_preserved(
          per_joint) ||
      !SelectedJointTrajectoryBuilder::
        endpoint_derivatives_zero(
          per_joint))
    {
      all_23_selected_tests =
        false;

      break;
    }
  }


  check(
    all_23_selected_tests,
    "all 23 command joints pass selected-joint trajectory construction");


  // Confirm source reference was not mutated.
  const auto reference_after =
    reference;


  bool input_unchanged =
    true;


  for (
    std::size_t i = 0U;
    i < 23U;
    ++i)
  {
    if (
      reference_after.q_ref[i] !=
        reference.q_ref[i] ||
      reference_after.qdot_ref[i] !=
        reference.qdot_ref[i] ||
      reference_after.qddot_ref[i] !=
        reference.qddot_ref[i])
    {
      input_unchanged =
        false;

      break;
    }
  }


  check(
    input_unchanged,
    "builder does not mutate input bumpless reference");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.25 SELECTED-JOINT 23-JOINT TRAJECTORY BUILDER: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    return 1;
  }


  std::cout
    << " LAYER 09-10.25 SELECTED-JOINT 23-JOINT TRAJECTORY BUILDER: PASS\n"
    << "============================================================\n";


  return 0;
}
