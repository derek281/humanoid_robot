#include <chrono>
#include <cmath>
#include <future>
#include <iostream>
#include <memory>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"

#include "encos_calibration_msgs/srv/apply_calibration_step.hpp"
#include "encos_calibration_msgs/srv/end_calibration_session.hpp"
#include "encos_calibration_msgs/srv/get_calibration_database.hpp"
#include "encos_calibration_msgs/srv/start_calibration_session.hpp"

#include "encos_calibration_runtime/calibration_runtime_node.hpp"

using namespace std::chrono_literals;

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

bool near(
  double lhs,
  double rhs,
  double tolerance = 1.0e-12)
{
  return
    std::abs(
      lhs - rhs) <=
    tolerance;
}

template<typename FutureT>
bool wait_ready(
  FutureT & future,
  std::chrono::milliseconds timeout)
{
  return
    future.wait_for(
      timeout) ==
    std::future_status::ready;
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
    << " LAYER 09-10.31 — RUNTIME VIRTUAL WORKFLOW TEST\n"
    << "============================================================\n";

  auto runtime =
    std::make_shared<
      encos_calibration_runtime::
        CalibrationRuntimeNode>();

  auto client_node =
    std::make_shared<rclcpp::Node>(
      "layer09_10_31_runtime_workflow_test_client");

  runtime->initialize_action_client(
    runtime);

  check(
    runtime->action_client_configured(),
    "public-gated action client remains configured");

  rclcpp::executors::
    MultiThreadedExecutor executor;

  executor.add_node(
    runtime);

  executor.add_node(
    client_node);

  std::thread spin_thread(
    [&executor]()
    {
      executor.spin();
    });

  auto start_session =
    client_node->create_client<
      encos_calibration_msgs::srv::
        StartCalibrationSession>(
          "/humanoid/calibration/session/start");

  auto apply_step =
    client_node->create_client<
      encos_calibration_msgs::srv::
        ApplyCalibrationStep>(
          "/humanoid/calibration/apply_step");

  auto get_database =
    client_node->create_client<
      encos_calibration_msgs::srv::
        GetCalibrationDatabase>(
          "/humanoid/calibration/get_database");

  auto end_session =
    client_node->create_client<
      encos_calibration_msgs::srv::
        EndCalibrationSession>(
          "/humanoid/calibration/session/end");

  check(
    start_session->wait_for_service(
      2s),
    "start-session service available");

  check(
    apply_step->wait_for_service(
      2s),
    "apply-step service available");

  check(
    get_database->wait_for_service(
      2s),
    "get-database service available");

  check(
    end_session->wait_for_service(
      2s),
    "end-session service available");


  auto start_request =
    std::make_shared<
      encos_calibration_msgs::srv::
        StartCalibrationSession::Request>();

  start_request->requested_mode =
    "VIRTUAL";

  start_request->requested_joint =
    "left_knee_joint";

  auto start_future =
    start_session->async_send_request(
      start_request);

  check(
    wait_ready(
      start_future,
      2s),
    "VIRTUAL pinned session response received");

  std::string session_id;

  if (
    start_future.valid() &&
    start_future.wait_for(
      0ms) ==
      std::future_status::ready)
  {
    const auto response =
      start_future.get();

    check(
      response->success,
      "VIRTUAL pinned session accepted");

    check(
      response->selected_joint ==
        "left_knee_joint",
      "session pinned to left_knee_joint");

    session_id =
      response->session_id;

    check(
      !session_id.empty(),
      "session ID generated");
  }


  using Step =
    encos_calibration_msgs::srv::
      ApplyCalibrationStep;

  auto send_step =
    [&](
      const std::shared_ptr<
        Step::Request> & request,
      const std::string & expected_state,
      const std::string & label)
    {
      auto future =
        apply_step->async_send_request(
          request);

      check(
        wait_ready(
          future,
          2s),
        label +
          " response received");

      if (
        !future.valid() ||
        future.wait_for(
          0ms) !=
          std::future_status::ready)
      {
        return std::shared_ptr<
          Step::Response>();
      }

      auto response =
        future.get();

      check(
        response->accepted,
        label +
          " accepted");

      check(
        response->current_state ==
          expected_state,
        label +
          " state=" +
          expected_state);

      check(
        response->joint_record.joint_name ==
          "left_knee_joint",
        label +
          " selected record returned");

      check(
        !response->joint_record.hardware_verified,
        label +
          " hardware_verified=false");

      return response;
    };


  {
    auto request =
      std::make_shared<
        Step::Request>();

    request->session_id =
      session_id;
    request->operation =
      "MAP";
    request->joint_name =
      "left_knee_joint";
    request->bus_name_known =
      true;
    request->bus_name =
      "virtual_can0";
    request->motor_id_known =
      true;
    request->motor_id =
      7U;

    send_step(
      request,
      "MAPPED",
      "MAP");
  }


  {
    auto request =
      std::make_shared<
        Step::Request>();

    request->session_id =
      session_id;
    request->operation =
      "CALIBRATE_DIRECTION";
    request->joint_name =
      "left_knee_joint";
    request->ros_reference_deltas =
      {0.05, 0.04, -0.05};
    request->motor_position_deltas =
      {0.04, 0.03, -0.04};

    const auto response =
      send_step(
        request,
        "DIRECTION_CALIBRATED",
        "CALIBRATE_DIRECTION");

    if (response)
    {
      check(
        response->joint_record.direction_sign_known &&
        response->joint_record.direction_sign == 1,
        "direction_sign=+1 returned");
    }
  }


  {
    auto request =
      std::make_shared<
        Step::Request>();

    request->session_id =
      session_id;
    request->operation =
      "CALIBRATE_ZERO";
    request->joint_name =
      "left_knee_joint";
    request->measured_motor_position_known =
      true;
    request->measured_motor_position_rad =
      0.25;
    request->desired_ros_reference_known =
      true;
    request->desired_ros_reference_rad =
      0.0;

    const auto response =
      send_step(
        request,
        "ZERO_CALIBRATED",
        "CALIBRATE_ZERO");

    if (response)
    {
      check(
        response->joint_record.zero_offset_known &&
        near(
          response->joint_record.zero_offset,
          -0.25),
        "zero_offset=-0.25 rad returned");
    }
  }


  {
    auto request =
      std::make_shared<
        Step::Request>();

    request->session_id =
      session_id;
    request->operation =
      "CAPTURE_MINIMUM_LIMIT";
    request->joint_name =
      "left_knee_joint";
    request->measured_motor_position_known =
      true;
    request->measured_motor_position_rad =
      -0.75;

    const auto response =
      send_step(
        request,
        "MIN_LIMIT_CALIBRATED",
        "CAPTURE_MINIMUM_LIMIT");

    if (response)
    {
      check(
        response->joint_record.mechanical_min_known &&
        near(
          response->joint_record.mechanical_min,
          -1.0),
        "mechanical_min=-1.0 rad returned");
    }
  }


  {
    auto request =
      std::make_shared<
        Step::Request>();

    request->session_id =
      session_id;
    request->operation =
      "CAPTURE_MAXIMUM_LIMIT";
    request->joint_name =
      "left_knee_joint";
    request->measured_motor_position_known =
      true;
    request->measured_motor_position_rad =
      1.25;

    const auto response =
      send_step(
        request,
        "MAX_LIMIT_CALIBRATED",
        "CAPTURE_MAXIMUM_LIMIT");

    if (response)
    {
      check(
        response->joint_record.mechanical_max_known &&
        near(
          response->joint_record.mechanical_max,
          1.0),
        "mechanical_max=1.0 rad returned");
    }
  }


  {
    auto request =
      std::make_shared<
        Step::Request>();

    request->session_id =
      session_id;
    request->operation =
      "GENERATE_OPERATING_LIMITS";
    request->joint_name =
      "left_knee_joint";
    request->lower_margin_known =
      true;
    request->lower_margin_rad =
      0.05;
    request->upper_margin_known =
      true;
    request->upper_margin_rad =
      0.05;

    const auto response =
      send_step(
        request,
        "VALIDATED",
        "GENERATE_OPERATING_LIMITS");

    if (response)
    {
      check(
        response->joint_record.validation_state ==
          "VALID",
        "validation_state=VALID returned");

      check(
        response->joint_record.operating_min_known &&
        near(
          response->joint_record.operating_min,
          -0.95),
        "operating_min=-0.95 rad returned");

      check(
        response->joint_record.operating_max_known &&
        near(
          response->joint_record.operating_max,
          0.95),
        "operating_max=0.95 rad returned");
    }
  }


  {
    auto request =
      std::make_shared<
        Step::Request>();

    request->session_id =
      session_id;
    request->operation =
      "VALIDATE";
    request->joint_name =
      "left_knee_joint";

    const auto response =
      send_step(
        request,
        "VERIFIED",
        "VALIDATE");

    if (response)
    {
      check(
        response->previous_state ==
          "VALIDATED",
        "final previous_state=VALIDATED");

      check(
        response->joint_record.verification_state ==
          "VIRTUAL_VERIFIED",
        "verification_state=VIRTUAL_VERIFIED");

      check(
        !response->joint_record.hardware_verified,
        "virtual verification does not set hardware_verified");
    }
  }


  {
    auto request =
      std::make_shared<
        encos_calibration_msgs::srv::
          GetCalibrationDatabase::Request>();

    auto future =
      get_database->async_send_request(
        request);

    check(
      wait_ready(
        future,
        2s),
      "final database response received");

    if (
      future.valid() &&
      future.wait_for(
        0ms) ==
        std::future_status::ready)
    {
      const auto response =
        future.get();

      check(
        response->success,
        "database success=true");

      check(
        response->database.command_joint_count ==
          23U,
        "database command_joint_count=23");

      check(
        response->database.mapped_joint_count ==
          1U,
        "mapped_joint_count=1");

      check(
        response->database.validated_joint_count ==
          1U,
        "validated_joint_count=1");

      check(
        response->database.verified_joint_count ==
          1U,
        "verified_joint_count=1");

      check(
        !response->database.hardware_verified,
        "database hardware_verified=false");

      bool found =
        false;

      for (const auto & record :
        response->database.joints)
      {
        if (
          record.joint_name ==
            "left_knee_joint")
        {
          found =
            true;

          check(
            record.calibration_state ==
              "VERIFIED",
            "database selected joint VERIFIED");

          check(
            record.verification_state ==
              "VIRTUAL_VERIFIED",
            "database selected joint VIRTUAL_VERIFIED");

          check(
            !record.hardware_verified,
            "database selected joint hardware_verified=false");
        }
      }

      check(
        found,
        "database contains left_knee_joint");
    }
  }


  {
    auto cross =
      std::make_shared<
        Step::Request>();

    cross->session_id =
      session_id;
    cross->operation =
      "VALIDATE";
    cross->joint_name =
      "right_knee_joint";

    auto future =
      apply_step->async_send_request(
        cross);

    check(
      wait_ready(
        future,
        2s),
      "cross-joint response received");

    if (
      future.valid() &&
      future.wait_for(
        0ms) ==
        std::future_status::ready)
    {
      check(
        !future.get()->accepted,
        "pinned session rejects cross-joint operation");
    }
  }


  {
    auto request =
      std::make_shared<
        encos_calibration_msgs::srv::
          EndCalibrationSession::Request>();

    request->session_id =
      session_id;

    request->save_before_close =
      false;

    auto future =
      end_session->async_send_request(
        request);

    check(
      wait_ready(
        future,
        2s),
      "end-session response received");

    if (
      future.valid() &&
      future.wait_for(
        0ms) ==
        std::future_status::ready)
    {
      check(
        future.get()->success,
        "virtual session closes without persistence in Layer 09-10.31");
    }
  }


  executor.cancel();

  if (spin_thread.joinable())
  {
    spin_thread.join();
  }


  std::cout
    << "============================================================\n";

  if (failures != 0)
  {
    std::cout
      << " LAYER 09-10.31 RUNTIME VIRTUAL WORKFLOW: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    rclcpp::shutdown();
    return 1;
  }

  std::cout
    << " LAYER 09-10.31 RUNTIME VIRTUAL WORKFLOW: PASS\n"
    << "============================================================\n";

  rclcpp::shutdown();
  return 0;
}
