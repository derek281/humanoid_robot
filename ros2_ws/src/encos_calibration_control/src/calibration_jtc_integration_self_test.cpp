#include <chrono>
#include <cmath>
#include <cstddef>
#include <future>
#include <iostream>
#include <memory>
#include <string>
#include <thread>

#include "control_msgs/action/follow_joint_trajectory.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"

#include "encos_driver/bumpless_calibration_command_initialization.hpp"
#include "encos_driver/selected_joint_trajectory_builder.hpp"

#include "encos_calibration_control/calibration_jtc_action_client.hpp"
#include "encos_calibration_control/calibration_jtc_goal_adapter.hpp"

using namespace std::chrono_literals;

namespace
{

using Action =
  control_msgs::action::
    FollowJointTrajectory;

using GoalHandle =
  rclcpp_action::ServerGoalHandle<
    Action>;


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


double duration_sec(
  const builtin_interfaces::msg::Duration &
    duration)
{
  return
    static_cast<double>(
      duration.sec) +
    static_cast<double>(
      duration.nanosec) /
    1000000000.0;
}


encos_driver::calibration::
JointStateSnapshotView
make_snapshot()
{
  encos_driver::calibration::
    JointStateSnapshotView snapshot;

  const auto & names =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        state_joint_order();

  snapshot.names.assign(
    names.begin(),
    names.end());

  for (
    std::size_t i = 0U;
    i < names.size();
    ++i)
  {
    snapshot.positions.push_back(
      -0.40 +
      0.03 *
      static_cast<double>(i));
  }

  return snapshot;
}


bool goal_shape_valid(
  const Action::Goal & goal)
{
  if (
    goal.trajectory.joint_names.size() !=
      23U ||
    goal.trajectory.points.size() !=
      2U)
  {
    return false;
  }

  const auto & expected =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        command_joint_order();

  for (
    std::size_t i = 0U;
    i < expected.size();
    ++i)
  {
    if (
      goal.trajectory.joint_names[i] !=
      expected[i])
    {
      return false;
    }

    if (
      goal.trajectory.joint_names[i] ==
        "left_wrist_yaw_joint" ||
      goal.trajectory.joint_names[i] ==
        "right_wrist_yaw_joint")
    {
      return false;
    }
  }

  const auto & p0 =
    goal.trajectory.points[0];

  const auto & p1 =
    goal.trajectory.points[1];

  if (
    p0.positions.size() != 23U ||
    p0.velocities.size() != 23U ||
    p0.accelerations.size() != 23U ||
    p1.positions.size() != 23U ||
    p1.velocities.size() != 23U ||
    p1.accelerations.size() != 23U)
  {
    return false;
  }

  if (
    duration_sec(
      p0.time_from_start) !=
      0.0)
  {
    return false;
  }

  if (
    duration_sec(
      p1.time_from_start) <=
      0.0)
  {
    return false;
  }

  std::size_t changed =
    0U;

  for (
    std::size_t i = 0U;
    i < 23U;
    ++i)
  {
    if (
      !std::isfinite(
        p0.positions[i]) ||
      !std::isfinite(
        p1.positions[i]) ||
      !std::isfinite(
        p0.velocities[i]) ||
      !std::isfinite(
        p1.velocities[i]) ||
      !std::isfinite(
        p0.accelerations[i]) ||
      !std::isfinite(
        p1.accelerations[i]))
    {
      return false;
    }

    if (
      p0.positions[i] !=
      p1.positions[i])
    {
      ++changed;
    }
  }

  return changed == 1U;
}

}  // namespace


int main(
  int argc,
  char ** argv)
{
  rclcpp::init(
    argc,
    argv);

  std::cout
    << "============================================================\n"
    << " LAYER 09-10.26 — CALIBRATION JTC ACTION INTEGRATION TEST\n"
    << "============================================================\n";


  const auto snapshot =
    make_snapshot();

  const auto reference =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        initialize(
          snapshot);

  check(
    reference.accepted,
    "bumpless 23-joint reference accepted");


  const auto selected_index =
    encos_driver::calibration::
      SelectedJointTrajectoryBuilder::
        find_joint_index(
          "left_knee_joint");

  check(
    selected_index.has_value(),
    "selected joint index found");


  const auto trajectory =
    encos_driver::calibration::
      SelectedJointTrajectoryBuilder::
        build(
          reference,
          "left_knee_joint",
          reference.q_ref[
            *selected_index] +
            0.05,
          0.40);

  check(
    trajectory.accepted,
    "selected-joint trajectory specification accepted");


  const auto goal_opt =
    encos_calibration_control::
      CalibrationJtcGoalAdapter::
        to_goal(
          trajectory);

  check(
    goal_opt.has_value(),
    "SelectedJointTrajectory converted to FollowJointTrajectory goal");


  if (!goal_opt.has_value())
  {
    rclcpp::shutdown();

    return 1;
  }


  const auto & goal =
    *goal_opt;


  check(
    goal.trajectory.joint_names.size() ==
      23U,
    "goal contains exactly 23 joint names");


  check(
    goal.trajectory.points.size() ==
      2U,
    "goal contains exactly two trajectory points");


  check(
    goal_shape_valid(
      goal),
    "goal shape/order/single-joint-change contract valid");


  check(
    duration_sec(
      goal.trajectory.points[0].
        time_from_start) == 0.0,
    "point 0 time_from_start = 0");


  check(
    std::abs(
      duration_sec(
        goal.trajectory.points[1].
          time_from_start) -
      0.40) <
      1.0e-9,
    "point 1 duration mapped exactly");


  bool point0_matches =
    true;

  bool point1_matches =
    true;


  for (
    std::size_t i = 0U;
    i < 23U;
    ++i)
  {
    if (
      goal.trajectory.points[0].
        positions[i] !=
      trajectory.start_point.
        positions[i])
    {
      point0_matches =
        false;
    }

    if (
      goal.trajectory.points[1].
        positions[i] !=
      trajectory.target_point.
        positions[i])
    {
      point1_matches =
        false;
    }
  }


  check(
    point0_matches,
    "FollowJointTrajectory point 0 exactly matches builder start point");


  check(
    point1_matches,
    "FollowJointTrajectory point 1 exactly matches builder target point");


  const std::string fake_action_name =
    "/layer09_10_26_test/"
    "follow_joint_trajectory";


  auto server_node =
    std::make_shared<rclcpp::Node>(
      "layer09_10_26_fake_jtc_server");


  auto client_node =
    std::make_shared<rclcpp::Node>(
      "layer09_10_26_calibration_action_client");


  bool server_goal_validated =
    false;


  auto server =
    rclcpp_action::create_server<
      Action>(
        server_node,
        fake_action_name,

        [&server_goal_validated](
          const rclcpp_action::GoalUUID &,
          std::shared_ptr<
            const Action::Goal>
              received_goal)
        {
          const bool valid =
            goal_shape_valid(
              *received_goal);

          server_goal_validated =
            valid;

          return
            valid ?
            rclcpp_action::GoalResponse::
              ACCEPT_AND_EXECUTE :
            rclcpp_action::GoalResponse::
              REJECT;
        },

        [](
          const std::shared_ptr<
            GoalHandle>)
        {
          return
            rclcpp_action::CancelResponse::
              ACCEPT;
        },

        [](
          const std::shared_ptr<
            GoalHandle>
              goal_handle)
        {
          std::thread(
            [goal_handle]()
            {
              auto result =
                std::make_shared<
                  Action::Result>();

              result->error_code =
                Action::Result::
                  SUCCESSFUL;

              result->error_string =
                "layer09_10_26 fake server success";

              goal_handle->succeed(
                result);
            }).detach();
        });


  rclcpp::executors::
    MultiThreadedExecutor executor;

  executor.add_node(
    server_node);

  executor.add_node(
    client_node);


  std::thread spin_thread(
    [&executor]()
    {
      executor.spin();
    });


  encos_calibration_control::
    CalibrationJtcActionClient client(
      client_node,
      fake_action_name);


  check(
    client.action_name() ==
      fake_action_name,
    "qualification client uses isolated fake action name");


  const auto action_result =
    client.send_goal_and_wait(
      goal,
      2000ms,
      2000ms);


  check(
    action_result.server_ready,
    "fake FollowJointTrajectory server discovered");


  check(
    action_result.goal_response_received,
    "goal response received");


  check(
    action_result.goal_accepted,
    "valid 23-joint goal accepted by fake JTC server");


  check(
    server_goal_validated,
    "fake server validated 23-joint two-point payload");


  check(
    action_result.result_received,
    "action result received");


  check(
    action_result.result_error_code ==
      Action::Result::SUCCESSFUL,
    "FollowJointTrajectory result error code = SUCCESSFUL");


  check(
    action_result.succeeded,
    "action client reports successful completion");


  executor.cancel();

  if (spin_thread.joinable())
  {
    spin_thread.join();
  }


  check(
    server != nullptr,
    "fake action server remained alive for qualification");


  std::cout
    << "============================================================\n";


  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.26 CALIBRATION ACTION / JTC INTEGRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    rclcpp::shutdown();

    return 1;
  }


  std::cout
    << " LAYER 09-10.26 CALIBRATION ACTION / JTC INTEGRATION: PASS\n"
    << "============================================================\n";


  rclcpp::shutdown();

  return 0;
}
