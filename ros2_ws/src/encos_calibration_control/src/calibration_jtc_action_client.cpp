#include "encos_calibration_control/calibration_jtc_action_client.hpp"

#include <future>
#include <utility>

namespace encos_calibration_control
{

CalibrationJtcActionClient::
CalibrationJtcActionClient(
  const rclcpp::Node::SharedPtr & node,
  const std::string & action_name)
: node_(node),
  action_name_(action_name)
{
  client_ =
    rclcpp_action::create_client<
      Action>(
        node_,
        action_name_);
}


const std::string &
CalibrationJtcActionClient::
action_name() const noexcept
{
  return action_name_;
}


bool
CalibrationJtcActionClient::
wait_for_server(
  std::chrono::milliseconds timeout)
{
  return
    client_->
      wait_for_action_server(
        timeout);
}


CalibrationJtcActionResult
CalibrationJtcActionClient::
send_goal_and_wait(
  const Action::Goal & goal,
  std::chrono::milliseconds
    goal_response_timeout,
  std::chrono::milliseconds
    result_timeout)
{
  CalibrationJtcActionResult result;

  result.server_ready =
    wait_for_server(
      goal_response_timeout);

  if (!result.server_ready)
  {
    result.message =
      "FollowJointTrajectory action server unavailable";

    return result;
  }

  auto goal_future =
    client_->async_send_goal(
      goal);

  if (
    goal_future.wait_for(
      goal_response_timeout) !=
    std::future_status::ready)
  {
    result.message =
      "FollowJointTrajectory goal response timeout";

    return result;
  }

  result.goal_response_received =
    true;

  const auto goal_handle =
    goal_future.get();

  if (!goal_handle)
  {
    result.message =
      "FollowJointTrajectory goal rejected";

    return result;
  }

  result.goal_accepted =
    true;

  auto result_future =
    client_->async_get_result(
      goal_handle);

  if (
    result_future.wait_for(
      result_timeout) !=
    std::future_status::ready)
  {
    result.message =
      "FollowJointTrajectory result timeout";

    return result;
  }

  result.result_received =
    true;

  const auto wrapped =
    result_future.get();

  if (wrapped.result)
  {
    result.result_error_code =
      wrapped.result->error_code;
  }

  if (
    wrapped.code !=
    rclcpp_action::ResultCode::
      SUCCEEDED)
  {
    result.message =
      "FollowJointTrajectory action result was not SUCCEEDED";

    return result;
  }

  if (!wrapped.result)
  {
    result.message =
      "FollowJointTrajectory returned null result";

    return result;
  }

  if (
    wrapped.result->error_code !=
    Action::Result::SUCCESSFUL)
  {
    result.message =
      "FollowJointTrajectory result error_code is not SUCCESSFUL";

    return result;
  }

  result.succeeded =
    true;

  result.message =
    "FollowJointTrajectory completed successfully";

  return result;
}

}  // namespace encos_calibration_control
