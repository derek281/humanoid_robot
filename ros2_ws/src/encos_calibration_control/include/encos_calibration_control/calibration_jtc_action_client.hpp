#pragma once

#include <chrono>
#include <memory>
#include <string>

#include "control_msgs/action/follow_joint_trajectory.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"

namespace encos_calibration_control
{

struct CalibrationJtcActionResult
{
  bool server_ready{false};

  bool goal_response_received{false};

  bool goal_accepted{false};

  bool result_received{false};

  bool succeeded{false};

  int result_error_code{0};

  std::string message;
};


class CalibrationJtcActionClient
{
public:
  using Action =
    control_msgs::action::
      FollowJointTrajectory;

  using GoalHandle =
    rclcpp_action::ClientGoalHandle<
      Action>;


  explicit CalibrationJtcActionClient(
    const rclcpp::Node::SharedPtr & node,
    const std::string & action_name =
      "/humanoid/control/follow_joint_trajectory");


  [[nodiscard]]
  const std::string &
  action_name() const noexcept;


  [[nodiscard]]
  bool wait_for_server(
    std::chrono::milliseconds timeout);


  [[nodiscard]]
  CalibrationJtcActionResult
  send_goal_and_wait(
    const Action::Goal & goal,
    std::chrono::milliseconds
      goal_response_timeout,
    std::chrono::milliseconds
      result_timeout);


private:
  rclcpp::Node::SharedPtr
    node_;

  std::string action_name_;

  rclcpp_action::Client<
    Action>::SharedPtr client_;
};

}  // namespace encos_calibration_control
