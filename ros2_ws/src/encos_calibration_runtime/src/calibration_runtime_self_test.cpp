#include <chrono>
#include <cstddef>
#include <future>
#include <iostream>
#include <memory>
#include <string>
#include <thread>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/joint_state.hpp"
#include "std_msgs/msg/string.hpp"

#include "encos_calibration_msgs/msg/calibration_status.hpp"

#include "encos_calibration_msgs/srv/apply_calibration_step.hpp"
#include "encos_calibration_msgs/srv/end_calibration_session.hpp"
#include "encos_calibration_msgs/srv/get_calibration_database.hpp"
#include "encos_calibration_msgs/srv/get_calibration_status.hpp"
#include "encos_calibration_msgs/srv/start_calibration_session.hpp"

#include "encos_driver/bumpless_calibration_command_initialization.hpp"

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
    << " LAYER 09-10.27 — CALIBRATION RUNTIME NODE TEST\n"
    << "============================================================\n";


  auto runtime =
    std::make_shared<
      encos_calibration_runtime::
        CalibrationRuntimeNode>();


  auto client_node =
    std::make_shared<rclcpp::Node>(
      "layer09_10_27_runtime_test_client");


  runtime->initialize_action_client(
    runtime);


  check(
    runtime->action_client_configured(),
    "Layer 09-10.26 action client configured");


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


  auto get_status =
    client_node->create_client<
      encos_calibration_msgs::srv::
        GetCalibrationStatus>(
          "/humanoid/calibration/get_status");


  auto get_database =
    client_node->create_client<
      encos_calibration_msgs::srv::
        GetCalibrationDatabase>(
          "/humanoid/calibration/get_database");


  auto start_session =
    client_node->create_client<
      encos_calibration_msgs::srv::
        StartCalibrationSession>(
          "/humanoid/calibration/session/start");


  auto end_session =
    client_node->create_client<
      encos_calibration_msgs::srv::
        EndCalibrationSession>(
          "/humanoid/calibration/session/end");


  auto apply_step =
    client_node->create_client<
      encos_calibration_msgs::srv::
        ApplyCalibrationStep>(
          "/humanoid/calibration/apply_step");


  check(
    get_status->
      wait_for_service(
        2s),
    "get_status service available");


  check(
    get_database->
      wait_for_service(
        2s),
    "get_database service available");


  check(
    start_session->
      wait_for_service(
        2s),
    "start_session service available");


  check(
    end_session->
      wait_for_service(
        2s),
    "end_session service available");


  check(
    apply_step->
      wait_for_service(
        2s),
    "apply_step service available");


  const auto graph_services =
    client_node->
      get_service_names_and_types();


  const std::array<std::string, 10>
    expected_services = {
      "/humanoid/calibration/get_status",
      "/humanoid/calibration/get_database",
      "/humanoid/calibration/session/start",
      "/humanoid/calibration/session/end",
      "/humanoid/calibration/apply_step",
      "/humanoid/calibration/save",
      "/humanoid/calibration/backup",
      "/humanoid/calibration/restore",
      "/humanoid/calibration/rollback",
      "/humanoid/calibration/reset_joint"
    };


  bool all_services_present =
    true;


  for (const auto & name :
    expected_services)
  {
    if (
      graph_services.find(name) ==
      graph_services.end())
    {
      all_services_present =
        false;

      break;
    }
  }


  check(
    all_services_present,
    "all 10 calibration service servers visible on ROS graph");


  const auto graph_topics =
    client_node->
      get_topic_names_and_types();


  const std::array<std::string, 4>
    expected_topics = {
      "/humanoid/calibration/status",
      "/humanoid/calibration/database",
      "/humanoid/calibration/joint_record",
      "/humanoid/calibration/event"
    };


  bool all_topics_present =
    true;


  for (const auto & name :
    expected_topics)
  {
    if (
      graph_topics.find(name) ==
      graph_topics.end())
    {
      all_topics_present =
        false;

      break;
    }
  }


  check(
    all_topics_present,
    "all 4 calibration publishers visible on ROS graph");


  auto status_request =
    std::make_shared<
      encos_calibration_msgs::srv::
        GetCalibrationStatus::Request>();


  auto status_future =
    get_status->
      async_send_request(
        status_request);


  check(
    wait_ready(
      status_future,
      2s),
    "get_status response received");


  if (
    status_future.valid() &&
    status_future.wait_for(
      0ms) ==
      std::future_status::ready)
  {
    const auto response =
      status_future.get();

    check(
      response->success,
      "get_status success=true");

    check(
      response->status.runtime_active,
      "runtime_active=true");

    check(
      response->status.
        command_joint_count == 23U,
      "status command_joint_count=23");

    check(
      !response->status.
        hardware_verified,
      "status hardware_verified=false");
  }


  auto db_request =
    std::make_shared<
      encos_calibration_msgs::srv::
        GetCalibrationDatabase::Request>();


  auto db_future =
    get_database->
      async_send_request(
        db_request);


  check(
    wait_ready(
      db_future,
      2s),
    "get_database response received");


  if (
    db_future.valid() &&
    db_future.wait_for(
      0ms) ==
      std::future_status::ready)
  {
    const auto response =
      db_future.get();

    check(
      response->success,
      "get_database success=true");

    check(
      response->database.
        command_joint_count == 23U,
      "database command_joint_count=23");

    check(
      response->database.
        joints.size() == 23U,
      "database contains 23 joint records");

    bool wrists_absent =
      true;

    for (const auto & record :
      response->database.joints)
    {
      if (
        record.joint_name ==
          "left_wrist_yaw_joint" ||
        record.joint_name ==
          "right_wrist_yaw_joint")
      {
        wrists_absent =
          false;
      }
    }

    check(
      wrists_absent,
      "database bootstrap view excludes state-only wrists");
  }


  auto joint_state_pub =
    client_node->create_publisher<
      sensor_msgs::msg::JointState>(
        "/joint_states",
        10);


  sensor_msgs::msg::JointState
    joint_state;


  const auto & state_names =
    encos_driver::calibration::
      BumplessCalibrationCommandInitialization::
        state_joint_order();


  joint_state.name.assign(
    state_names.begin(),
    state_names.end());


  for (
    std::size_t i = 0U;
    i < state_names.size();
    ++i)
  {
    joint_state.position.push_back(
      -0.25 +
      0.02 *
      static_cast<double>(i));
  }


  for (int i = 0; i < 5; ++i)
  {
    joint_state_pub->publish(
      joint_state);

    std::this_thread::sleep_for(
      50ms);
  }


  check(
    runtime->
      has_complete_joint_state_for_test(),
    "runtime captures complete 25-state snapshot and bumpless reference");


  auto gate_pub =
    client_node->create_publisher<
      std_msgs::msg::String>(
        "/humanoid/safety/"
        "position_trajectory_gate_status",
        10);


  std_msgs::msg::String
    gate_false;

  gate_false.data =
    "{\"joint_limit_ok\":false,"
    "\"authorization_policy\":"
    "\"JOINT_LIMIT_ONLY\"}";


  for (int i = 0; i < 5; ++i)
  {
    gate_pub->publish(
      gate_false);

    std::this_thread::sleep_for(
      50ms);
  }


  check(
    !runtime->
      joint_limit_ok_for_test(),
    "runtime consumes joint_limit_ok=false from gate status");


  std_msgs::msg::String
    gate_true;

  gate_true.data =
    "{\"joint_limit_ok\":true,"
    "\"authorization_policy\":"
    "\"JOINT_LIMIT_ONLY\"}";


  for (int i = 0; i < 5; ++i)
  {
    gate_pub->publish(
      gate_true);

    std::this_thread::sleep_for(
      50ms);
  }


  check(
    runtime->
      joint_limit_ok_for_test(),
    "runtime authorization recovers when joint_limit_ok=true");


  auto start_request =
    std::make_shared<
      encos_calibration_msgs::srv::
        StartCalibrationSession::Request>();


  start_request->requested_mode =
    "VIRTUAL";

  start_request->requested_joint =
    "left_knee_joint";


  auto start_future =
    start_session->
      async_send_request(
        start_request);


  check(
    wait_ready(
      start_future,
      2s),
    "start_session response received");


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
      "VIRTUAL pinned session starts");

    check(
      response->selected_joint ==
        "left_knee_joint",
      "selected joint returned");

    session_id =
      response->session_id;

    check(
      !session_id.empty(),
      "generated session ID returned");
  }


  auto concurrent_future =
    start_session->
      async_send_request(
        start_request);


  check(
    wait_ready(
      concurrent_future,
      2s),
    "concurrent start response received");


  if (
    concurrent_future.valid() &&
    concurrent_future.wait_for(
      0ms) ==
      std::future_status::ready)
  {
    check(
      !concurrent_future.get()->
        success,
      "concurrent second session rejected");
  }


  auto apply_request =
    std::make_shared<
      encos_calibration_msgs::srv::
        ApplyCalibrationStep::Request>();


  apply_request->session_id =
    session_id;

  apply_request->operation =
    "VALIDATE";

  apply_request->joint_name =
    "left_knee_joint";


  auto apply_future =
    apply_step->
      async_send_request(
        apply_request);


  check(
    wait_ready(
      apply_future,
      2s),
    "apply_step response received");


  if (
    apply_future.valid() &&
    apply_future.wait_for(
      0ms) ==
      std::future_status::ready)
  {
    const auto response =
      apply_future.get();

    check(
      !response->accepted,
      "operation dispatch remains disabled in Layer 09-10.27");

    check(
      response->message ==
        "OPERATION_DISPATCH_DEFERRED_TO_LAYER_09_10_31",
      "deferred-operation message is explicit");
  }


  auto cross_joint =
    std::make_shared<
      encos_calibration_msgs::srv::
        ApplyCalibrationStep::Request>();


  cross_joint->session_id =
    session_id;

  cross_joint->operation =
    "VALIDATE";

  cross_joint->joint_name =
    "right_knee_joint";


  auto cross_future =
    apply_step->
      async_send_request(
        cross_joint);


  check(
    wait_ready(
      cross_future,
      2s),
    "cross-joint apply response received");


  if (
    cross_future.valid() &&
    cross_future.wait_for(
      0ms) ==
      std::future_status::ready)
  {
    const auto response =
      cross_future.get();

    check(
      !response->accepted,
      "pinned session rejects cross-joint operation");
  }


  auto end_request =
    std::make_shared<
      encos_calibration_msgs::srv::
        EndCalibrationSession::Request>();


  end_request->session_id =
    session_id;

  end_request->save_before_close =
    false;


  auto end_future =
    end_session->
      async_send_request(
        end_request);


  check(
    wait_ready(
      end_future,
      2s),
    "end_session response received");


  if (
    end_future.valid() &&
    end_future.wait_for(
      0ms) ==
      std::future_status::ready)
  {
    const auto response =
      end_future.get();

    check(
      response->success,
      "clean session closes");

    check(
      response->final_state ==
        "IDLE",
      "session returns to IDLE");
  }


  check(
    runtime->
      event_sequence_for_test() >=
      3U,
    "runtime event sequence increments");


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
      << " LAYER 09-10.27 CALIBRATION RUNTIME NODE: FAIL\n"
      << " FAILURE_COUNT="
      << failures
      << '\n'
      << "============================================================\n";

    rclcpp::shutdown();

    return 1;
  }


  std::cout
    << " LAYER 09-10.27 CALIBRATION RUNTIME NODE: PASS\n"
    << "============================================================\n";


  rclcpp::shutdown();

  return 0;
}
