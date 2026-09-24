#include <chrono>
#include <future>
#include <iostream>
#include <memory>
#include <set>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"

#include "encos_calibration_msgs/srv/apply_calibration_step.hpp"
#include "encos_calibration_msgs/srv/end_calibration_session.hpp"
#include "encos_calibration_msgs/srv/get_calibration_database.hpp"
#include "encos_calibration_msgs/srv/start_calibration_session.hpp"

#include "encos_calibration_runtime/calibration_runtime_node.hpp"
#include "encos_driver/full_23_joint_virtual_calibration.hpp"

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
    << " LAYER 09-10.32 — RUNTIME FULL 23-JOINT SERVICE TEST\n"
    << "============================================================\n";


  auto runtime =
    std::make_shared<
      encos_calibration_runtime::
        CalibrationRuntimeNode>();


  auto client_node =
    std::make_shared<rclcpp::Node>(
      "layer09_10_32_full_virtual_test_client");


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


  auto start_client =
    client_node->create_client<
      encos_calibration_msgs::srv::
        StartCalibrationSession>(
          "/humanoid/calibration/session/start");


  auto step_client =
    client_node->create_client<
      encos_calibration_msgs::srv::
        ApplyCalibrationStep>(
          "/humanoid/calibration/apply_step");


  auto database_client =
    client_node->create_client<
      encos_calibration_msgs::srv::
        GetCalibrationDatabase>(
          "/humanoid/calibration/get_database");


  auto end_client =
    client_node->create_client<
      encos_calibration_msgs::srv::
        EndCalibrationSession>(
          "/humanoid/calibration/session/end");


  check(
    start_client->wait_for_service(
      2s),
    "start-session service available");


  check(
    step_client->wait_for_service(
      2s),
    "apply-step service available");


  check(
    database_client->wait_for_service(
      2s),
    "get-database service available");


  check(
    end_client->wait_for_service(
      2s),
    "end-session service available");


  auto start_request =
    std::make_shared<
      encos_calibration_msgs::srv::
        StartCalibrationSession::Request>();


  start_request->requested_mode =
    "VIRTUAL";

  start_request->requested_joint =
    "";


  auto start_future =
    start_client->async_send_request(
      start_request);


  check(
    wait_ready(
      start_future,
      2s),
    "unbound VIRTUAL session response received");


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
      "unbound VIRTUAL session accepted");


    check(
      response->selected_joint.empty(),
      "session is unbound");


    session_id =
      response->session_id;


    check(
      !session_id.empty(),
      "session ID generated");
  }


  std::size_t operation_count =
    0U;


  auto send =
    [&](
      const std::shared_ptr<
        encos_calibration_msgs::srv::
          ApplyCalibrationStep::Request> &
            request,
      const std::string & expected_state)
    {
      auto future =
        step_client->async_send_request(
          request);


      if (!wait_ready(
        future,
        2s))
      {
        std::cout
          << "FAIL: timeout "
          << request->joint_name
          << " "
          << request->operation
          << '\n';

        ++failures;

        return false;
      }


      const auto response =
        future.get();


      ++operation_count;


      if (
        !response->accepted ||
        response->current_state !=
          expected_state)
      {
        std::cout
          << "FAIL: "
          << request->joint_name
          << " "
          << request->operation
          << " accepted="
          << (
            response->accepted ?
            "true" :
            "false")
          << " current_state="
          << response->current_state
          << " message="
          << response->message
          << '\n';

        ++failures;

        return false;
      }


      if (
        response->joint_record.
          hardware_verified)
      {
        std::cout
          << "FAIL: "
          << request->joint_name
          << " hardware_verified unexpectedly true\n";

        ++failures;

        return false;
      }


      return true;
    };


  using Address =
    encos_driver::calibration::
      VirtualJointAddress;


  const auto & topology =
    encos_driver::calibration::
      Full23JointVirtualCalibration::
        topology();


  std::set<std::string>
    completed_joints;


  for (const Address & address :
    topology)
  {
    bool joint_ok =
      true;


    {
      auto request =
        std::make_shared<
          encos_calibration_msgs::srv::
            ApplyCalibrationStep::Request>();

      request->session_id =
        session_id;

      request->operation =
        "MAP";

      request->joint_name =
        address.joint_name;

      request->bus_name_known =
        true;

      request->bus_name =
        address.bus_name;

      request->motor_id_known =
        true;

      request->motor_id =
        address.motor_id;

      joint_ok =
        send(
          request,
          "MAPPED") &&
        joint_ok;
    }


    {
      auto request =
        std::make_shared<
          encos_calibration_msgs::srv::
            ApplyCalibrationStep::Request>();

      request->session_id =
        session_id;

      request->operation =
        "CALIBRATE_DIRECTION";

      request->joint_name =
        address.joint_name;

      request->ros_reference_deltas =
        {0.05, 0.04, -0.05};

      request->motor_position_deltas =
        {0.04, 0.03, -0.04};

      joint_ok =
        send(
          request,
          "DIRECTION_CALIBRATED") &&
        joint_ok;
    }


    {
      auto request =
        std::make_shared<
          encos_calibration_msgs::srv::
            ApplyCalibrationStep::Request>();

      request->session_id =
        session_id;

      request->operation =
        "CALIBRATE_ZERO";

      request->joint_name =
        address.joint_name;

      request->measured_motor_position_known =
        true;

      request->measured_motor_position_rad =
        0.25;

      request->desired_ros_reference_known =
        true;

      request->desired_ros_reference_rad =
        0.0;

      joint_ok =
        send(
          request,
          "ZERO_CALIBRATED") &&
        joint_ok;
    }


    {
      auto request =
        std::make_shared<
          encos_calibration_msgs::srv::
            ApplyCalibrationStep::Request>();

      request->session_id =
        session_id;

      request->operation =
        "CAPTURE_MINIMUM_LIMIT";

      request->joint_name =
        address.joint_name;

      request->measured_motor_position_known =
        true;

      request->measured_motor_position_rad =
        -0.75;

      joint_ok =
        send(
          request,
          "MIN_LIMIT_CALIBRATED") &&
        joint_ok;
    }


    {
      auto request =
        std::make_shared<
          encos_calibration_msgs::srv::
            ApplyCalibrationStep::Request>();

      request->session_id =
        session_id;

      request->operation =
        "CAPTURE_MAXIMUM_LIMIT";

      request->joint_name =
        address.joint_name;

      request->measured_motor_position_known =
        true;

      request->measured_motor_position_rad =
        1.25;

      joint_ok =
        send(
          request,
          "MAX_LIMIT_CALIBRATED") &&
        joint_ok;
    }


    {
      auto request =
        std::make_shared<
          encos_calibration_msgs::srv::
            ApplyCalibrationStep::Request>();

      request->session_id =
        session_id;

      request->operation =
        "GENERATE_OPERATING_LIMITS";

      request->joint_name =
        address.joint_name;

      request->lower_margin_known =
        true;

      request->lower_margin_rad =
        0.05;

      request->upper_margin_known =
        true;

      request->upper_margin_rad =
        0.05;

      joint_ok =
        send(
          request,
          "VALIDATED") &&
        joint_ok;
    }


    {
      auto request =
        std::make_shared<
          encos_calibration_msgs::srv::
            ApplyCalibrationStep::Request>();

      request->session_id =
        session_id;

      request->operation =
        "VALIDATE";

      request->joint_name =
        address.joint_name;

      joint_ok =
        send(
          request,
          "VERIFIED") &&
        joint_ok;
    }


    if (joint_ok)
    {
      completed_joints.insert(
        address.joint_name);

      std::cout
        << "PASS: "
        << address.joint_name
        << " full seven-stage workflow"
        << '\n';
    }
  }


  check(
    operation_count ==
      161U,
    "runtime service operation count = 161");


  check(
    completed_joints.size() ==
      23U,
    "23 command joints completed");


  {
    auto wrist_request =
      std::make_shared<
        encos_calibration_msgs::srv::
          ApplyCalibrationStep::Request>();

    wrist_request->session_id =
      session_id;

    wrist_request->operation =
      "MAP";

    wrist_request->joint_name =
      "left_wrist_yaw_joint";

    wrist_request->bus_name_known =
      true;

    wrist_request->bus_name =
      "virtual_can0";

    wrist_request->motor_id_known =
      true;

    wrist_request->motor_id =
      1U;


    auto future =
      step_client->async_send_request(
        wrist_request);


    check(
      wait_ready(
        future,
        2s),
      "state-only wrist rejection response received");


    if (
      future.valid() &&
      future.wait_for(
        0ms) ==
        std::future_status::ready)
    {
      check(
        !future.get()->accepted,
        "state-only wrist calibration rejected");
    }
  }


  {
    auto request =
      std::make_shared<
        encos_calibration_msgs::srv::
          GetCalibrationDatabase::Request>();


    auto future =
      database_client->async_send_request(
        request);


    check(
      wait_ready(
        future,
        2s),
      "final 23-joint database response received");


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


      const auto & database =
        response->database;


      check(
        database.command_joint_count ==
          23U,
        "database command_joint_count=23");


      check(
        database.joints.size() ==
          23U,
        "database record count=23");


      check(
        database.mapped_joint_count ==
          23U,
        "database mapped_joint_count=23");


      check(
        database.direction_calibrated_joint_count ==
          23U,
        "database direction_calibrated_joint_count=23");


      check(
        database.zero_calibrated_joint_count ==
          23U,
        "database zero_calibrated_joint_count=23");


      check(
        database.min_limit_calibrated_joint_count ==
          23U,
        "database min_limit_calibrated_joint_count=23");


      check(
        database.max_limit_calibrated_joint_count ==
          23U,
        "database max_limit_calibrated_joint_count=23");


      check(
        database.validated_joint_count ==
          23U,
        "database validated_joint_count=23");


      check(
        database.verified_joint_count ==
          23U,
        "database verified_joint_count=23");


      check(
        database.error_joint_count ==
          0U,
        "database error_joint_count=0");


      check(
        !database.hardware_verified,
        "database hardware_verified=false");


      std::size_t
        virtual_verified_count =
          0U;

      std::size_t
        hardware_verified_count =
          0U;

      std::set<std::string>
        final_names;


      for (const auto & record :
        database.joints)
      {
        final_names.insert(
          record.joint_name);


        if (
          record.calibration_state ==
            "VERIFIED" &&
          record.validation_state ==
            "VALID" &&
          record.verification_state ==
            "VIRTUAL_VERIFIED")
        {
          ++virtual_verified_count;
        }


        if (
          record.hardware_verified)
        {
          ++hardware_verified_count;
        }
      }


      check(
        virtual_verified_count ==
          23U,
        "23 records are VERIFIED/VALID/VIRTUAL_VERIFIED");


      check(
        hardware_verified_count ==
          0U,
        "0 records are hardware_verified");


      check(
        final_names.count(
          "left_wrist_yaw_joint") ==
          0U,
        "left wrist yaw absent from database");


      check(
        final_names.count(
          "right_wrist_yaw_joint") ==
          0U,
        "right wrist yaw absent from database");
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
      end_client->async_send_request(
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
        "full virtual session closes without persistence");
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
      << " LAYER 09-10.32 RUNTIME FULL 23-JOINT VIRTUAL CALIBRATION: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    rclcpp::shutdown();

    return 1;
  }


  std::cout
    << " LAYER 09-10.32 RUNTIME FULL 23-JOINT VIRTUAL CALIBRATION: PASS\n"
    << "============================================================\n";


  rclcpp::shutdown();

  return 0;
}
