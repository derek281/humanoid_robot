#include "encos_driver/encos_system_interface.hpp"
#include "encos_driver/encos_motor_map.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <exception>
#include <functional>
#include <cstdint>
#include <limits>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>

#include "hardware_interface/types/hardware_interface_type_values.hpp"
#include "pluginlib/class_list_macros.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp/executors/single_threaded_executor.hpp"
#include "std_msgs/msg/float64_multi_array.hpp"
#include <chrono>
#include <cstdlib>
#include <fstream>
#include <regex>
#include <sstream>
#include <sys/stat.h>

namespace encos_driver
{

namespace
{

bool has_interface(
  const std::vector<hardware_interface::InterfaceInfo> & interfaces,
  const std::string & name)
{
  return std::any_of(
    interfaces.begin(),
    interfaces.end(),
    [&name](const hardware_interface::InterfaceInfo & interface_info)
    {
      return interface_info.name == name;
    });
}


bool valid_transport_pair(
  const std::string & bus0,
  const std::string & bus1)
{
  const bool virtual_pair =
    bus0 == "vcan0" &&
    bus1 == "vcan1";

  const bool physical_pair =
    bus0 == "can0" &&
    bus1 == "can1";

  return virtual_pair || physical_pair;
}

}  // namespace



// RAW_CALIBRATION_BRIDGE_IMPLEMENTATION
namespace
{

constexpr const char * kRawCalibrationCommandTopic =
  "/humanoid/calibration/encos/raw_position_command";

constexpr double kRawCalibrationMaximumStepRad =
  0.020000001;

constexpr double kRawCalibrationPositionMinRad =
  -12.5;

constexpr double kRawCalibrationPositionMaxRad =
  12.5;

}  // namespace


bool
EncosSystemInterface::
start_raw_calibration_command_bridge()
{
  if (raw_calibration_node_)
  {
    return true;
  }

  const auto logger =
    rclcpp::get_logger(
      "EncosSystemInterface");

  try
  {
    raw_calibration_node_ =
      std::make_shared<rclcpp::Node>(
        "encos_raw_calibration_command_bridge");

    raw_calibration_subscription_ =
      raw_calibration_node_->create_subscription<
        std_msgs::msg::Float64MultiArray>(
        kRawCalibrationCommandTopic,
        rclcpp::QoS(10),
        std::bind(
          &EncosSystemInterface::
            on_raw_calibration_command,
          this,
          std::placeholders::_1));

    raw_calibration_executor_ =
      std::make_shared<
        rclcpp::executors::
          SingleThreadedExecutor>();

    raw_calibration_executor_->add_node(
      raw_calibration_node_);

    raw_calibration_thread_ =
      std::thread(
        [this]()
        {
          raw_calibration_executor_->spin();
        });

    RCLCPP_INFO(
      logger,
      "Raw ENCOS calibration POSITION bridge ready on %s.",
      kRawCalibrationCommandTopic);

    return true;
  }
  catch (const std::exception & exc)
  {
    RCLCPP_ERROR(
      logger,
      "Failed to start raw calibration command bridge: %s",
      exc.what());

    stop_raw_calibration_command_bridge();

    return false;
  }
}


void
EncosSystemInterface::
stop_raw_calibration_command_bridge() noexcept
{
  try
  {
    if (raw_calibration_executor_)
    {
      raw_calibration_executor_->cancel();
    }

    if (raw_calibration_thread_.joinable())
    {
      raw_calibration_thread_.join();
    }

    if (
      raw_calibration_executor_ &&
      raw_calibration_node_)
    {
      raw_calibration_executor_->remove_node(
        raw_calibration_node_);
    }
  }
  catch (...)
  {
  }

  raw_calibration_subscription_.reset();
  raw_calibration_executor_.reset();
  raw_calibration_node_.reset();

  std::scoped_lock lock(
    raw_calibration_mutex_);

  raw_calibration_command_ =
    RawCalibrationCommand{};

  raw_calibration_latched_ =
    false;
}


void
EncosSystemInterface::
on_raw_calibration_command(
  const std_msgs::msg::
    Float64MultiArray::SharedPtr msg)
{
  const auto logger =
    rclcpp::get_logger(
      "EncosSystemInterface");

  if (
    !msg ||
    msg->data.size() != 4U)
  {
    RCLCPP_ERROR(
      logger,
      "Rejected raw calibration command: "
      "expected [1, can_number, motor_id, raw_target_rad].");

    return;
  }

  const double action =
    msg->data[0];

  const double can_value =
    msg->data[1];

  const double motor_value =
    msg->data[2];

  const double raw_target =
    msg->data[3];

  if (
    !std::isfinite(action) ||
    !std::isfinite(can_value) ||
    !std::isfinite(motor_value) ||
    !std::isfinite(raw_target))
  {
    RCLCPP_ERROR(
      logger,
      "Rejected non-finite raw calibration command.");

    return;
  }

  if (
    std::abs(
      action - 1.0) > 1e-9)
  {
    RCLCPP_ERROR(
      logger,
      "Rejected raw calibration command: action must be 1.");

    return;
  }

  const auto can_number =
    static_cast<long long>(
      std::llround(
        can_value));

  const auto motor_id =
    static_cast<long long>(
      std::llround(
        motor_value));

  if (
    std::abs(
      can_value -
      static_cast<double>(
        can_number)) > 1e-9 ||
    (
      can_number != 0LL &&
      can_number != 1LL))
  {
    RCLCPP_ERROR(
      logger,
      "Rejected raw calibration command: "
      "CAN number must be 0 or 1.");

    return;
  }

  if (
    std::abs(
      motor_value -
      static_cast<double>(
        motor_id)) > 1e-9 ||
    motor_id <= 0LL ||
    motor_id >=
      static_cast<long long>(
        protocol::kSpecialCanId))
  {
    RCLCPP_ERROR(
      logger,
      "Rejected raw calibration command: "
      "invalid ENCOS motor ID.");

    return;
  }

  if (
    raw_target <
      kRawCalibrationPositionMinRad ||
    raw_target >
      kRawCalibrationPositionMaxRad)
  {
    RCLCPP_ERROR(
      logger,
      "Rejected raw calibration target %.6f rad: "
      "outside [%.3f, %.3f] rad.",
      raw_target,
      kRawCalibrationPositionMinRad,
      kRawCalibrationPositionMaxRad);

    return;
  }

  {
    std::scoped_lock lock(
      raw_calibration_mutex_);

    raw_calibration_command_.valid =
      true;

    raw_calibration_command_.can_number =
      static_cast<std::size_t>(
        can_number);

    raw_calibration_command_.motor_id =
      static_cast<std::uint16_t>(
        motor_id);

    raw_calibration_command_.raw_target_rad =
      raw_target;

    raw_calibration_command_.request_sequence =
      ++raw_calibration_request_sequence_;

    raw_calibration_latched_ =
      true;
  }

  RCLCPP_WARN(
    logger,
    "RAW CALIBRATION POSITION request accepted: "
    "logical CAN %lld / motor ID %lld / "
    "target %.6f rad. "
    "JTC output bypassed until restart.",
    can_number,
    motor_id,
    raw_target);
}


bool
EncosSystemInterface::
raw_calibration_mode_requested() const
{
  std::scoped_lock lock(
    raw_calibration_mutex_);

  return (
    raw_calibration_latched_ &&
    raw_calibration_command_.valid);
}


hardware_interface::return_type
EncosSystemInterface::
write_raw_calibration_position()
{
  if (
    !active_ ||
    !core_ ||
    !core_->running())
  {
    return hardware_interface::return_type::OK;
  }

  RawCalibrationCommand request;

  {
    std::scoped_lock lock(
      raw_calibration_mutex_);

    request =
      raw_calibration_command_;
  }

  if (!request.valid)
  {
    return hardware_interface::return_type::OK;
  }

  std::size_t driver_index =
    driver_config_.joints.size();

  for (
    std::size_t i = 0;
    i < driver_config_.joints.size();
    ++i)
  {
    const auto & cfg =
      driver_config_.joints[i];

    if (
      cfg.bus_index ==
        request.can_number &&
      cfg.actuator_id ==
        request.motor_id)
    {
      driver_index = i;
      break;
    }
  }

  const auto logger =
    rclcpp::get_logger(
      "EncosSystemInterface");

  if (
    driver_index >=
      driver_config_.joints.size())
  {
    RCLCPP_ERROR(
      logger,
      "Raw calibration address not found: "
      "logical CAN %zu / motor ID %u.",
      request.can_number,
      static_cast<unsigned>(
        request.motor_id));

    return hardware_interface::return_type::OK;
  }

  const auto states =
    core_->motor_states();

  if (
    driver_index >=
      states.size())
  {
    RCLCPP_ERROR(
      logger,
      "Raw calibration DriverCore state index mismatch.");

    return hardware_interface::return_type::ERROR;
  }

  const auto & state =
    states[driver_index];

  if (
    !state.feedback_valid ||
    !state.feedback_fresh ||
    !state.communication_online ||
    state.fault_active ||
    state.fault_latched ||
    !std::isfinite(
      state.raw_position_rad))
  {
    RCLCPP_ERROR(
      logger,
      "Raw calibration command blocked: "
      "fresh fault-free raw feedback required.");

    return hardware_interface::return_type::OK;
  }

  const double raw_delta =
    request.raw_target_rad -
    state.raw_position_rad;

  if (
    !std::isfinite(
      raw_delta) ||
    std::abs(
      raw_delta) >
      kRawCalibrationMaximumStepRad)
  {
    RCLCPP_ERROR(
      logger,
      "Raw calibration command blocked: "
      "target-current raw step %.6f rad "
      "exceeds %.6f rad.",
      raw_delta,
      kRawCalibrationMaximumStepRad);

    return hardware_interface::return_type::OK;
  }

  const auto & cfg =
    driver_config_.joints[
      driver_index];

  MotorCommand command;

  command.mode =
    ControlMode::position;

  command.position_rad =
    request.raw_target_rad;

  command.position_is_raw =
    true;

  command.velocity_rad_s =
    0.0;

  command.effort =
    0.0;

  command.kp =
    0.0;

  command.kd =
    0.0;

  command.velocity_limit_rad_s =
    cfg.velocity_max_rad_s;

  command.current_limit_a =
    cfg.current_max_a;

  command.sequence =
    ++raw_calibration_driver_sequence_;

  command.stamp_ns =
    core_->monotonic_now_ns();

  command.valid =
    true;

  std::string error;

  if (
    !core_->submit_command(
      driver_index,
      command,
      error))
  {
    RCLCPP_ERROR(
      logger,
      "Raw calibration submit_command rejected: %s",
      error.c_str());

    return hardware_interface::return_type::OK;
  }

  if (
    !state.enabled ||
    state.control_mode !=
      ControlMode::position)
  {
    if (
      !core_->set_enabled(
        driver_index,
        true,
        ControlMode::position,
        error))
    {
      RCLCPP_ERROR(
        logger,
        "Raw calibration motor enable rejected: %s",
        error.c_str());

      return hardware_interface::return_type::OK;
    }
  }

  return hardware_interface::return_type::OK;
}


EncosSystemInterface::~EncosSystemInterface()
{
  stop_raw_calibration_command_bridge();

  stop_calibration_reload_thread();
  if (core_)
  {
    core_->set_safety_permit(false, false);
    core_->set_power_permit(false);
    core_->disable_all();
    core_->stop();
  }
}



bool EncosSystemInterface::load_calibration_file_non_rt(std::string & error)
{
  std::ifstream input(calibration_file_path_);

  if (!input.is_open())
  {
    error = "cannot open calibration file: " + calibration_file_path_;
    return false;
  }

  if (info_.joints.size() != kCalibrationJointCount)
  {
    error = "calibration reload requires exactly 23 command joints";
    return false;
  }

  std::unordered_map<std::string, std::size_t> joint_index;
  joint_index.reserve(info_.joints.size());

  for (std::size_t i = 0; i < info_.joints.size(); ++i)
  {
    const auto inserted =
      joint_index.emplace(info_.joints[i].name, i);

    if (!inserted.second)
    {
      error =
        "duplicate ros2_control joint name: " +
        info_.joints[i].name;
      return false;
    }
  }

  std::array<int, kCalibrationJointCount> next_direction{};
  std::array<double, kCalibrationJointCount> next_adjust{};
  std::array<bool, kCalibrationJointCount> saw_joint{};
  std::array<bool, kCalibrationJointCount> saw_direction{};
  std::array<bool, kCalibrationJointCount> saw_adjust{};

  next_direction.fill(1);
  next_adjust.fill(0.0);

  const std::regex joint_re(
    R"(^  ([A-Za-z0-9_]+):[[:space:]]*$)");

  const std::regex direction_re(
    R"(^    direction:[[:space:]]*(-?1)[[:space:]]*$)");

  const std::regex adjust_re(
    R"(^    adjust_rad:[[:space:]]*([-+0-9.eE]+)[[:space:]]*$)");

  bool schema_ok = false;
  bool joints_section = false;
  bool have_current_joint = false;
  std::size_t current_index = 0U;

  std::string line;

  while (std::getline(input, line))
  {
    if (!line.empty() && line.back() == '\r')
    {
      line.pop_back();
    }

    if (line == "schema_version: 1")
    {
      schema_ok = true;
      continue;
    }

    if (line == "joints:")
    {
      joints_section = true;
      have_current_joint = false;
      continue;
    }

    if (!joints_section)
    {
      continue;
    }

    std::smatch match;

    if (std::regex_match(line, match, joint_re))
    {
      const std::string joint_name = match[1].str();
      const auto it = joint_index.find(joint_name);

      if (it == joint_index.end())
      {
        error =
          "unknown joint in calibration file: " +
          joint_name;
        return false;
      }

      current_index = it->second;

      if (saw_joint[current_index])
      {
        error =
          "duplicate joint in calibration file: " +
          joint_name;
        return false;
      }

      saw_joint[current_index] = true;
      have_current_joint = true;
      continue;
    }

    if (!have_current_joint)
    {
      continue;
    }

    if (std::regex_match(line, match, direction_re))
    {
      const int direction = std::stoi(match[1].str());

      if (direction != -1 && direction != 1)
      {
        error =
          "direction must be -1 or +1 for " +
          info_.joints[current_index].name;
        return false;
      }

      next_direction[current_index] = direction;
      saw_direction[current_index] = true;
      continue;
    }

    if (std::regex_match(line, match, adjust_re))
    {
      double adjust = 0.0;

      try
      {
        adjust = std::stod(match[1].str());
      }
      catch (const std::exception &)
      {
        error =
          "invalid adjust_rad for " +
          info_.joints[current_index].name;
        return false;
      }

      if (!std::isfinite(adjust))
      {
        error =
          "non-finite adjust_rad for " +
          info_.joints[current_index].name;
        return false;
      }

      next_adjust[current_index] = adjust;
      saw_adjust[current_index] = true;
      continue;
    }
  }

  if (!schema_ok)
  {
    error = "calibration schema_version must be 1";
    return false;
  }

  if (!joints_section)
  {
    error = "calibration joints section missing";
    return false;
  }

  for (std::size_t i = 0; i < kCalibrationJointCount; ++i)
  {
    if (!saw_joint[i])
    {
      error =
        "calibration joint missing: " +
        info_.joints[i].name;
      return false;
    }

    if (!saw_direction[i])
    {
      error =
        "calibration direction missing: " +
        info_.joints[i].name;
      return false;
    }

    if (!saw_adjust[i])
    {
      error =
        "calibration adjust_rad missing: " +
        info_.joints[i].name;
      return false;
    }
  }

  // Publish only after the complete candidate has validated.
  for (std::size_t i = 0; i < kCalibrationJointCount; ++i)
  {
    calibration_direction_[i].store(
      next_direction[i],
      std::memory_order_release);

    calibration_adjust_rad_[i].store(
      next_adjust[i],
      std::memory_order_release);
  }

  return true;
}


void EncosSystemInterface::calibration_reload_loop()
{
  const auto logger =
    rclcpp::get_logger("EncosSystemInterface");

  struct stat previous_stat {};
  bool previous_valid = false;

  while (!calibration_reload_stop_.load(std::memory_order_acquire))
  {
    struct stat current_stat {};

    if (::stat(calibration_file_path_.c_str(), &current_stat) == 0)
    {
      const bool changed =
        !previous_valid ||
        current_stat.st_mtim.tv_sec != previous_stat.st_mtim.tv_sec ||
        current_stat.st_mtim.tv_nsec != previous_stat.st_mtim.tv_nsec ||
        current_stat.st_size != previous_stat.st_size;

      if (changed)
      {
        std::string error;

        if (load_calibration_file_non_rt(error))
        {
          previous_stat = current_stat;
          previous_valid = true;

          RCLCPP_INFO(
            logger,
            "ENCOS calibration table reloaded from %s",
            calibration_file_path_.c_str());
        }
        else
        {
          RCLCPP_ERROR(
            logger,
            "Rejected ENCOS calibration reload from %s: %s",
            calibration_file_path_.c_str(),
            error.c_str());
        }
      }
    }

    std::this_thread::sleep_for(
      std::chrono::milliseconds(250));
  }
}


void EncosSystemInterface::start_calibration_reload_thread()
{
  stop_calibration_reload_thread();

  calibration_reload_stop_.store(
    false,
    std::memory_order_release);

  calibration_reload_thread_ =
    std::thread(
      &EncosSystemInterface::calibration_reload_loop,
      this);
}


void EncosSystemInterface::stop_calibration_reload_thread() noexcept
{
  calibration_reload_stop_.store(
    true,
    std::memory_order_release);

  if (calibration_reload_thread_.joinable())
  {
    calibration_reload_thread_.join();
  }
}


hardware_interface::CallbackReturn
EncosSystemInterface::on_init(
  const hardware_interface::HardwareInfo & info)
{
  if (
    hardware_interface::SystemInterface::on_init(info) !=
    hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  const auto logger =
    rclcpp::get_logger("EncosSystemInterface");

  if (info_.joints.size() != kExpectedActuatedJointCount)
  {
    RCLCPP_ERROR(
      logger,
      "ENCOS requires exactly %zu actuated joints; got %zu.",
      kExpectedActuatedJointCount,
      info_.joints.size());

    return hardware_interface::CallbackReturn::ERROR;
  }

  const auto can0_it =
    info_.hardware_parameters.find("can0_interface");

  const auto can1_it =
    info_.hardware_parameters.find("can1_interface");

  if (
    can0_it == info_.hardware_parameters.end() ||
    can1_it == info_.hardware_parameters.end())
  {
    RCLCPP_ERROR(
      logger,
      "ENCOS requires can0_interface and can1_interface.");

    return hardware_interface::CallbackReturn::ERROR;
  }

  if (!valid_transport_pair(
        can0_it->second,
        can1_it->second))
  {
    RCLCPP_ERROR(
      logger,
      "Unsupported ENCOS transport pair '%s'/'%s'. "
      "Allowed: vcan0/vcan1 or can0/can1.",
      can0_it->second.c_str(),
      can1_it->second.c_str());

    return hardware_interface::CallbackReturn::ERROR;
  }

  std::unordered_map<std::string, std::size_t>
    expected_index;

  expected_index.reserve(kEncosMotorMap.size());

  for (std::size_t i = 0;
       i < kEncosMotorMap.size();
       ++i)
  {
    expected_index.emplace(
      kEncosMotorMap[i].joint_name,
      i);
  }

  std::unordered_set<std::string> seen;

  seen.reserve(info_.joints.size());

  ros_to_driver_index_.clear();
  ros_to_driver_index_.reserve(info_.joints.size());

  for (const auto & joint : info_.joints)
  {
    if (
      joint.command_interfaces.size() != 1U ||
      !has_interface(
        joint.command_interfaces,
        hardware_interface::HW_IF_POSITION))
    {
      RCLCPP_ERROR(
        logger,
        "Joint '%s' must expose exactly one position command interface.",
        joint.name.c_str());

      return hardware_interface::CallbackReturn::ERROR;
    }

    if (
      !has_interface(
        joint.state_interfaces,
        hardware_interface::HW_IF_POSITION) ||
      !has_interface(
        joint.state_interfaces,
        hardware_interface::HW_IF_VELOCITY))
    {
      RCLCPP_ERROR(
        logger,
        "Joint '%s' must expose position and velocity state interfaces.",
        joint.name.c_str());

      return hardware_interface::CallbackReturn::ERROR;
    }

    const auto mapping =
      expected_index.find(joint.name);

    if (mapping == expected_index.end())
    {
      RCLCPP_ERROR(
        logger,
        "Unexpected ENCOS joint '%s'.",
        joint.name.c_str());

      return hardware_interface::CallbackReturn::ERROR;
    }

    if (!seen.emplace(joint.name).second)
    {
      RCLCPP_ERROR(
        logger,
        "Duplicate ENCOS joint '%s'.",
        joint.name.c_str());

      return hardware_interface::CallbackReturn::ERROR;
    }

    ros_to_driver_index_.push_back(
      mapping->second);
  }

  if (seen.size() != kEncosMotorMap.size())
  {
    RCLCPP_ERROR(
      logger,
      "ENCOS joint set incomplete: %zu/%zu.",
      seen.size(),
      kEncosMotorMap.size());

    return hardware_interface::CallbackReturn::ERROR;
  }

  driver_config_ = DriverConfig{};

  driver_config_.buses = {
    BusConfig{
      can0_it->second,
      1000000
    },
    BusConfig{
      can1_it->second,
      1000000
    },
  };

  driver_config_.control_rate_hz = 50.0;
  driver_config_.boot_delay_ms = 5000;
  driver_config_.command_timeout_ms = 350;

  //
  // VCAN under WSL can experience Python scheduling jitter.
  // Physical CAN keeps the production 150 ms watchdog.
  //
  if (can0_it->second == "vcan0")
  {
    driver_config_.feedback_timeout_ms = 500;
  }
  else
  {
    driver_config_.feedback_timeout_ms = 150;
  }

  driver_config_.communication_timeout_ms = 500;
  driver_config_.special_timeout_ms = 1200;
  driver_config_.special_quiet_ms = 600;
  driver_config_.tx_inter_frame_gap_us = 150;
  driver_config_.discovery_period_ms = 250;
  driver_config_.discovery_state_timeout_ms = 1500;
  driver_config_.maintenance_enabled = false;
  driver_config_.allow_zero_current_feedback_probe = false;

  driver_config_.joints.clear();
  driver_config_.joints.reserve(kEncosMotorMap.size());

  for (const auto & expected : kEncosMotorMap)
  {
    JointConfig joint;

    joint.name = expected.joint_name;
    joint.group_name = expected.group_name;
    joint.actuator_model = "ENCOS";

    joint.actuator_id =
      expected.motor_id;

    joint.bus_index =
      expected.bus_index;

    //
    // NOTE:
    // These limits are deliberately NOT used for command authority
    // in this feedback-only qualification stage.
    //
    joint.direction = 1;
    joint.position_offset_rad = 0.0;
    joint.position_min_rad = -12.5;
    joint.position_max_rad = 12.5;
    joint.velocity_max_rad_s = 18.0;
    joint.current_max_a = 30.0;
    joint.torque_max_nm = 30.0;
    joint.torque_constant_nm_per_a = 1.0;
    joint.default_kp = 10.0;
    joint.default_kd = 0.2;

    driver_config_.joints.push_back(
      std::move(joint));
  }

  std::string error;

  DriverCore validation_core(
    driver_config_);

  if (!validation_core.validate(error))
  {
    RCLCPP_ERROR(
      logger,
      "DriverCore configuration invalid: %s",
      error.c_str());

    return hardware_interface::CallbackReturn::ERROR;
  }

  const double nan =
    std::numeric_limits<double>::quiet_NaN();

  raw_position_state_.assign(kExpectedActuatedJointCount, nan);

  raw_velocity_state_.assign(kExpectedActuatedJointCount, nan);

  can_number_state_.assign(kExpectedActuatedJointCount, nan);

  motor_id_state_.assign(kExpectedActuatedJointCount, nan);

  feedback_age_state_.assign(kExpectedActuatedJointCount, nan);

  feedback_fresh_state_.assign(kExpectedActuatedJointCount, 0.0);

  communication_online_state_.assign(kExpectedActuatedJointCount, 0.0);

  raw_fault_state_.assign(kExpectedActuatedJointCount, nan);

  position_state_.assign(
    kExpectedActuatedJointCount,
    nan);

  velocity_state_.assign(
    kExpectedActuatedJointCount,
    nan);

  current_state_.assign(
    kExpectedActuatedJointCount,
    nan);

  estimated_torque_state_.assign(
    kExpectedActuatedJointCount,
    nan);

  motor_temperature_state_.assign(
    kExpectedActuatedJointCount,
    nan);

  mos_temperature_state_.assign(
    kExpectedActuatedJointCount,
    nan);

  position_command_.assign(
    kExpectedActuatedJointCount,
    nan);



  // DASHBOARD_LOGICAL_ENCOS_ADDRESS_STATE

  // Logical CAN number + motor ID only. Linux can/vcan names stay private.

  for (std::size_t ros_index = 0; ros_index < ros_to_driver_index_.size(); ++ros_index)

  {

    const std::size_t driver_index = ros_to_driver_index_[ros_index];


    if (driver_index >= driver_config_.joints.size())

    {

      RCLCPP_ERROR(

        logger,

        "Decoded ENCOS address metadata index out of range.");

      return hardware_interface::CallbackReturn::ERROR;

    }


    const auto & config = driver_config_.joints[driver_index];


    can_number_state_[ros_index] =

      static_cast<double>(config.bus_index);


    motor_id_state_[ros_index] =

      static_cast<double>(config.actuator_id);

  }
core_.reset();
  active_ = false;

  RCLCPP_INFO(
    logger,
    "ENCOS full-23 feedback backend initialized: "
    "%s + %s.",
    can0_it->second.c_str(),
    can1_it->second.c_str());

  RCLCPP_WARN(
    logger,
    "ENCOS full-23 POSITION writer installed; output remains unarmed "
    "until all 23 bumpless references and fresh feedback are available.");


  const auto calibration_file_it =
    info_.hardware_parameters.find("calibration_file");

  if (calibration_file_it == info_.hardware_parameters.end() ||
      calibration_file_it->second.empty())
  {
    RCLCPP_ERROR(
      logger,
      "calibration_file hardware parameter is required.");

    return hardware_interface::CallbackReturn::ERROR;
  }

  calibration_file_path_ = calibration_file_it->second;

  if (const char * override_path =
        std::getenv("HUMANOID_ENCOS_CALIBRATION_FILE");
      override_path != nullptr && override_path[0] != '\0')
  {
    calibration_file_path_ = override_path;

    RCLCPP_WARN(
      logger,
      "Using HUMANOID_ENCOS_CALIBRATION_FILE test/runtime override: %s",
      calibration_file_path_.c_str());
  }

  std::string calibration_error;

  if (!load_calibration_file_non_rt(calibration_error))
  {
    RCLCPP_ERROR(
      logger,
      "Initial ENCOS calibration load failed from %s: %s",
      calibration_file_path_.c_str(),
      calibration_error.c_str());

    return hardware_interface::CallbackReturn::ERROR;
  }

  RCLCPP_INFO(
    logger,
    "Initial ENCOS calibration loaded from %s",
    calibration_file_path_.c_str());

return hardware_interface::CallbackReturn::SUCCESS;
}


std::vector<hardware_interface::StateInterface>
EncosSystemInterface::export_state_interfaces()
{
  std::vector<hardware_interface::StateInterface>
    interfaces;

  interfaces.reserve(
    kExpectedActuatedJointCount * 6U);

  for (std::size_t i = 0;
       i < info_.joints.size();
       ++i)
  {
    interfaces.emplace_back(
      info_.joints[i].name,
      hardware_interface::HW_IF_POSITION,
      &position_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      hardware_interface::HW_IF_VELOCITY,
      &velocity_state_[i]);
    interfaces.emplace_back(
      info_.joints[i].name,
      "can_number",
      &can_number_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      "motor_id",
      &motor_id_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      "feedback_age",
      &feedback_age_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      "feedback_fresh",
      &feedback_fresh_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      "communication_online",
      &communication_online_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      "raw_fault",
      &raw_fault_state_[i]);


    interfaces.emplace_back(
      info_.joints[i].name,
      "current",
      &current_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      "estimated_torque",
      &estimated_torque_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      "motor_temperature",
      &motor_temperature_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      "mos_temperature",
      &mos_temperature_state_[i]);
  }

    const double raw_state_nan =
    std::numeric_limits<double>::quiet_NaN();

  raw_position_.assign(info_.joints.size(), raw_state_nan);
  raw_velocity_.assign(info_.joints.size(), raw_state_nan);
  raw_current_.assign(info_.joints.size(), raw_state_nan);

  for (std::size_t raw_i = 0; raw_i < info_.joints.size(); ++raw_i)
  {
    interfaces.emplace_back(
      info_.joints[raw_i].name,
      "raw_position",
      &raw_position_[raw_i]);

    interfaces.emplace_back(
      info_.joints[raw_i].name,
      "raw_velocity",
      &raw_velocity_[raw_i]);

    interfaces.emplace_back(
      info_.joints[raw_i].name,
      "raw_current",
      &raw_current_[raw_i]);
  }

  joint_current_.assign(
    info_.joints.size(),
    std::numeric_limits<double>::quiet_NaN());

  for (std::size_t joint_current_i = 0;
       joint_current_i < info_.joints.size();
       ++joint_current_i)
  {
    interfaces.emplace_back(
      info_.joints[joint_current_i].name,
      "joint_current",
      &joint_current_[joint_current_i]);
  }

return interfaces;
}

std::vector<hardware_interface::CommandInterface>
EncosSystemInterface::export_command_interfaces()
{
  std::vector<hardware_interface::CommandInterface>
    interfaces;

  interfaces.reserve(
    kExpectedActuatedJointCount);

  for (std::size_t i = 0;
       i < info_.joints.size();
       ++i)
  {
    interfaces.emplace_back(
      info_.joints[i].name,
      hardware_interface::HW_IF_POSITION,
      &position_command_[i]);
  }

  return interfaces;
}


// FULL23_CONTROLLER_ACTIVATION_GATE_IMPL
hardware_interface::return_type
EncosSystemInterface::prepare_command_mode_switch(
  const std::vector<std::string> & start_interfaces,
  const std::vector<std::string> & stop_interfaces)
{
  const auto logger =
    rclcpp::get_logger("EncosSystemInterface");

  const auto count_our_position_interfaces =
    [this](const std::vector<std::string> & interfaces)
    {
      std::size_t count = 0U;

      for (const auto & interface_name : interfaces)
      {
        for (const auto & joint : info_.joints)
        {
          if (
            interface_name ==
            joint.name + "/" + hardware_interface::HW_IF_POSITION)
          {
            ++count;
            break;
          }
        }
      }

      return count;
    };

  const std::size_t start_count =
    count_our_position_interfaces(start_interfaces);

  const std::size_t stop_count =
    count_our_position_interfaces(stop_interfaces);

  if (
    start_count != 0U &&
    start_count != kExpectedActuatedJointCount)
  {
    RCLCPP_ERROR(
      logger,
      "Rejecting partial ENCOS POSITION controller start: %zu/%zu interfaces.",
      start_count,
      kExpectedActuatedJointCount);

    return hardware_interface::return_type::ERROR;
  }

  if (
    stop_count != 0U &&
    stop_count != kExpectedActuatedJointCount)
  {
    RCLCPP_ERROR(
      logger,
      "Rejecting partial ENCOS POSITION controller stop: %zu/%zu interfaces.",
      stop_count,
      kExpectedActuatedJointCount);

    return hardware_interface::return_type::ERROR;
  }

  return hardware_interface::return_type::OK;
}


hardware_interface::return_type
EncosSystemInterface::perform_command_mode_switch(
  const std::vector<std::string> & start_interfaces,
  const std::vector<std::string> & stop_interfaces)
{
  const auto logger =
    rclcpp::get_logger("EncosSystemInterface");

  const auto count_our_position_interfaces =
    [this](const std::vector<std::string> & interfaces)
    {
      std::size_t count = 0U;

      for (const auto & interface_name : interfaces)
      {
        for (const auto & joint : info_.joints)
        {
          if (
            interface_name ==
            joint.name + "/" + hardware_interface::HW_IF_POSITION)
          {
            ++count;
            break;
          }
        }
      }

      return count;
    };

  const std::size_t start_count =
    count_our_position_interfaces(start_interfaces);

  const std::size_t stop_count =
    count_our_position_interfaces(stop_interfaces);

  if (stop_count == kExpectedActuatedJointCount)
  {
    position_command_mode_active_.store(
      false,
      std::memory_order_release);

    position_output_armed_ = false;
    command_sequence_ = 0U;

    if (core_)
    {
      core_->set_safety_permit(false, false);
      core_->set_power_permit(false);
      core_->disable_all();
    }

    RCLCPP_WARN(
      logger,
      "ENCOS full-23 POSITION controller released; motor output disabled.");
  }

  if (start_count == kExpectedActuatedJointCount)
  {
    // read() has already initialized q_ref from calibrated q_actual.
    // write() performs the final all-joint bumpless check before arm.
    position_output_armed_ = false;
    command_sequence_ = 0U;

    position_command_mode_active_.store(
      true,
      std::memory_order_release);

    RCLCPP_INFO(
      logger,
      "ENCOS full-23 POSITION controller owns all 23 command interfaces; "
      "writer may arm after bumpless validation.");
  }

  return hardware_interface::return_type::OK;
}


hardware_interface::CallbackReturn
EncosSystemInterface::on_activate(
  const rclcpp_lifecycle::State &)
{
  const auto logger =
    rclcpp::get_logger("EncosSystemInterface");

  if (core_)
  {
    core_->set_safety_permit(false, false);
    core_->set_power_permit(false);
    core_->disable_all();
    core_->stop();
    core_.reset();
  }

  // FULL23_POSITION_CALIBRATION_SNAPSHOT
  // q_joint = direction*q_raw + adjust, therefore DriverCore's
  // normal POSITION inverse is q_raw = direction*(q_joint-adjust).
  if (
    ros_to_driver_index_.size() != kExpectedActuatedJointCount ||
    driver_config_.joints.size() != kExpectedActuatedJointCount)
  {
    RCLCPP_ERROR(logger, "Cannot activate full-23 POSITION output: mapping/config count mismatch.");
    return hardware_interface::CallbackReturn::ERROR;
  }

  for (std::size_t ros_index = 0;
       ros_index < ros_to_driver_index_.size();
       ++ros_index)
  {
    const std::size_t driver_index = ros_to_driver_index_[ros_index];
    if (driver_index >= driver_config_.joints.size())
    {
      RCLCPP_ERROR(logger, "Cannot activate full-23 POSITION output: invalid driver index.");
      return hardware_interface::CallbackReturn::ERROR;
    }

    const int direction = calibration_direction_[ros_index].load(std::memory_order_acquire);
    const double adjust_rad = calibration_adjust_rad_[ros_index].load(std::memory_order_acquire);

    if ((direction != -1 && direction != 1) || !std::isfinite(adjust_rad))
    {
      RCLCPP_ERROR(
        logger,
        "Cannot activate full-23 POSITION output: invalid calibration for '%s'.",
        info_.joints[ros_index].name.c_str());
      return hardware_interface::CallbackReturn::ERROR;
    }

    auto & joint_config = driver_config_.joints[driver_index];
    joint_config.direction = direction;
    joint_config.position_offset_rad = adjust_rad;
  }

  core_ =
    std::make_unique<DriverCore>(
      driver_config_);

  //
  // No command authority during this qualification.
  //
  core_->set_safety_permit(false, false);
  core_->set_power_permit(false);

  std::string error;

  if (!core_->start(error))
  {
    RCLCPP_WARN(
      logger,
      "DriverCore start failed: %s",
      error.c_str());

    RCLCPP_WARN(
      logger,
      "ENCOS CAN backend unavailable. "
      "Entering DEGRADED/OFFLINE ros2_control mode.");

    //
    // Layer 09-13.08J:
    //
    // Missing/invalid physical CAN must not terminate controller_manager.
    // Keep the ros2_control hardware component ACTIVE while the physical
    // DriverCore is absent.
    //
    // read() already publishes NaN state when core_ is null/not running.
    // write() already returns OK without transmission when core_ is
    // null/not running.
    //
    // Therefore this mode provides controller/JTC infrastructure only.
    // It provides NO motor command authority.
    //
    core_.reset();

    active_ = true;
    position_output_armed_ = false;
    command_sequence_ = 0U;

    position_command_mode_active_.store(
      false,
      std::memory_order_release);

    start_calibration_reload_thread();

    RCLCPP_WARN(
      logger,
      "ENCOS OFFLINE mode ACTIVE: "
      "state feedback is invalid/NaN and motor output is inhibited.");

    return hardware_interface::CallbackReturn::SUCCESS;
  }

  core_->set_safety_permit(false, false);
  core_->set_power_permit(false);

  active_ = true;
  position_output_armed_ = false;
  command_sequence_ = 0U;
  position_command_mode_active_.store(
    false,
    std::memory_order_release);

  RCLCPP_INFO(
    logger,
    "ENCOS full-23 feedback backend ACTIVE.");

  RCLCPP_WARN(
    logger,
    "ENCOS full-23 POSITION writer waiting for a bumpless 23-joint baseline.");

    start_calibration_reload_thread();


  // RAW_CALIBRATION_ACTIVATE_BRIDGE
  {
    std::scoped_lock lock(
      raw_calibration_mutex_);

    raw_calibration_command_ =
      RawCalibrationCommand{};

    raw_calibration_latched_ =
      false;
  }

  if (!start_raw_calibration_command_bridge())
  {
    return hardware_interface::
      CallbackReturn::ERROR;
  }

return hardware_interface::CallbackReturn::SUCCESS;
}


hardware_interface::CallbackReturn
EncosSystemInterface::on_deactivate(
  const rclcpp_lifecycle::State &)
{
  // RAW_CALIBRATION_DEACTIVATE_BRIDGE
  stop_raw_calibration_command_bridge();


  stop_calibration_reload_thread();

  active_ = false;
  position_output_armed_ = false;
  command_sequence_ = 0U;
  position_command_mode_active_.store(
    false,
    std::memory_order_release);

  if (core_)
  {
    core_->set_safety_permit(false, false);
    core_->set_power_permit(false);
    core_->disable_all();
    core_->stop();
    core_.reset();
  }

  RCLCPP_INFO(
    rclcpp::get_logger("EncosSystemInterface"),
    "ENCOS full-23 backend deactivated.");

  return hardware_interface::CallbackReturn::SUCCESS;
}


hardware_interface::return_type
EncosSystemInterface::read(
  const rclcpp::Time &,
  const rclcpp::Duration &)
{
  // TEMP_READ_STALL_DIAGNOSTIC
  const std::uint64_t read_entry_ns =
    core_ ? core_->monotonic_now_ns() : 0U;

  static std::uint64_t previous_read_entry_ns = 0U;

  if (
    core_ &&
    previous_read_entry_ns != 0U &&
    read_entry_ns >= previous_read_entry_ns)
  {
    const double read_entry_gap_ms =
      static_cast<double>(
        read_entry_ns - previous_read_entry_ns) /
      1.0e6;

    if (read_entry_gap_ms > 100.0)
    {
      RCLCPP_WARN(
        rclcpp::get_logger("EncosSystemInterface"),
        "READ_ENTRY_GAP_DIAG: read() entry gap = %.3f ms.",
        read_entry_gap_ms);
    }
  }

  previous_read_entry_ns = read_entry_ns;
  const double nan =
    std::numeric_limits<double>::quiet_NaN();

  if (
    !active_ ||
    !core_ ||
    !core_->running())
  {
    std::fill(
      position_state_.begin(),
      position_state_.end(),
      nan);

    std::fill(
      velocity_state_.begin(),
      velocity_state_.end(),
      nan);

    std::fill(
      current_state_.begin(),
      current_state_.end(),
      nan);

    std::fill(
      estimated_torque_state_.begin(),
      estimated_torque_state_.end(),
      nan);

    std::fill(
      motor_temperature_state_.begin(),
      motor_temperature_state_.end(),
      nan);

    std::fill(
      mos_temperature_state_.begin(),
      mos_temperature_state_.end(),
      nan);

    return hardware_interface::return_type::OK;
  }

  const auto states =
    core_->motor_states();

  if (
    states.size() !=
    driver_config_.joints.size())
  {
    RCLCPP_ERROR(
      rclcpp::get_logger("EncosSystemInterface"),
      "DriverCore returned %zu states; expected %zu.",
      states.size(),
      driver_config_.joints.size());

    return hardware_interface::return_type::ERROR;
  }

  for (std::size_t ros_index = 0;
       ros_index < ros_to_driver_index_.size();
       ++ros_index)
  {
    const std::size_t driver_index =
      ros_to_driver_index_[ros_index];

    const auto & state =
      states[driver_index];

    // DASHBOARD_DECODED_ENCOS_RUNTIME_STATE
    feedback_age_state_[ros_index] =
      state.feedback_age_s;

    feedback_fresh_state_[ros_index] =
      state.feedback_fresh ? 1.0 : 0.0;

    communication_online_state_[ros_index] =
      state.communication_online ? 1.0 : 0.0;

    raw_fault_state_[ros_index] =
      static_cast<double>(state.raw_fault);


    if (
      state.feedback_valid &&
      state.feedback_fresh &&
      state.communication_online &&
      std::isfinite(state.position_rad) &&
      std::isfinite(state.velocity_rad_s))
    {
      // COORDINATE_OWNERSHIP_DRIVERCORE
      //
      // DriverCore already applies the activation-time calibration:
      //
      //   q_joint = direction * q_raw + adjust
      //   v_joint = direction * v_raw
      //
      // Therefore SystemInterface must export DriverCore's calibrated
      // state exactly once while preserving the true raw ENCOS values
      // on the custom raw interfaces.
      raw_position_state_[ros_index] =
        state.raw_position_rad;

      raw_velocity_state_[ros_index] =
        state.raw_velocity_rad_s;

      raw_position_[ros_index] =
        state.raw_position_rad;

      raw_velocity_[ros_index] =
        state.raw_velocity_rad_s;

      position_state_[ros_index] =
        state.position_rad;

      velocity_state_[ros_index] =
        state.velocity_rad_s;

      current_state_[ros_index] =
        std::isfinite(state.current_a)
        ? state.current_a
        : nan;
      raw_current_[ros_index] = current_state_[ros_index];
      joint_current_[ros_index] =
      static_cast<double>(calibration_direction_[ros_index].load(std::memory_order_acquire)) *
      raw_current_[ros_index];

      estimated_torque_state_[ros_index] =
        std::isfinite(state.estimated_torque_nm)
        ? state.estimated_torque_nm
        : nan;

      motor_temperature_state_[ros_index] =
        std::isfinite(state.motor_temperature_c)
        ? state.motor_temperature_c
        : nan;

      mos_temperature_state_[ros_index] =
        std::isfinite(state.mos_temperature_c)
        ? state.mos_temperature_c
        : nan;

      //
      // Bumpless normal-JTC reference initialization.
      // state.position_rad is already the calibrated joint coordinate.
      //
      if (!std::isfinite(
            position_command_[ros_index]))
      {
        position_command_[ros_index] =
          state.position_rad;
      }
    }
    else
    {
      raw_position_state_[ros_index] = nan;
      raw_velocity_state_[ros_index] = nan;

      position_state_[ros_index] = nan;
      raw_position_[ros_index] = nan;

      velocity_state_[ros_index] = nan;
      raw_velocity_[ros_index] = nan;
      current_state_[ros_index] = nan;
      raw_current_[ros_index] = current_state_[ros_index];
      joint_current_[ros_index] =
      static_cast<double>(calibration_direction_[ros_index].load(std::memory_order_acquire)) *
      raw_current_[ros_index];
      estimated_torque_state_[ros_index] = nan;
      motor_temperature_state_[ros_index] = nan;
      mos_temperature_state_[ros_index] = nan;
    }
  }

  return hardware_interface::return_type::OK;
}

hardware_interface::return_type
EncosSystemInterface::write(
  const rclcpp::Time &,
  const rclcpp::Duration &)
{
  // RAW_CALIBRATION_WRITE_OVERRIDE
  //
  // Once a raw calibration request is accepted, calibration
  // owns ENCOS output until hardware deactivation/restart.
  // JTC remains active in ROS but is not forwarded here.
  if (raw_calibration_mode_requested())
  {
    return write_raw_calibration_position();
  }


  // FULL23_POSITION_WRITE_PATH
  //
  // Normal command owner: JointTrajectoryController.
  // Normal command semantic: position_is_raw=false.
  // Software trajectory authorization remains upstream JOINT_LIMIT_ONLY.
  //
  // The limits below intentionally reuse the already-qualified Stage-2B
  // values for the first VCAN qualification. They are not final physical
  // hardware tuning values.
  constexpr double kBumplessArmToleranceRad = 0.020;
  constexpr double kQualificationVelocityLimitRadS = 0.50;
  constexpr double kQualificationCurrentLimitA = 0.50;

  if (!active_ || !core_ || !core_->running())
  {
    return hardware_interface::return_type::OK;
  }

  const auto logger =
    rclcpp::get_logger("EncosSystemInterface");

  // TEMP_WRITE_DURATION_DIAGNOSTIC
  const std::uint64_t write_function_start_ns =
    core_->monotonic_now_ns();

  // TEMP_WRITE_GAP_DIAGNOSTIC
  //
  // Diagnostic only. No command/control semantics are changed.
  // At the intended 50 Hz controller-manager rate, the normal
  // write interval is approximately 20 ms.
  const std::uint64_t write_entry_ns =
    core_->monotonic_now_ns();

  static std::uint64_t previous_write_entry_ns = 0U;

  if (
    previous_write_entry_ns != 0U &&
    write_entry_ns >= previous_write_entry_ns)
  {
    const double write_gap_ms =
      static_cast<double>(
        write_entry_ns - previous_write_entry_ns) /
      1.0e6;

    if (write_gap_ms > 100.0)
    {
      RCLCPP_WARN(
        logger,
        "WRITE_GAP_DIAG: EncosSystemInterface::write() "
        "entry gap = %.3f ms "
        "(expected approximately 20 ms at 50 Hz).",
        write_gap_ms);
    }
  }

  previous_write_entry_ns =
    write_entry_ns;

  // FULL23_WAIT_FOR_JTC_OWNERSHIP
  // ros2_control starts write() before JTC necessarily owns the
  // command interfaces. Never arm motors in that window.
  if (
    !position_command_mode_active_.load(
      std::memory_order_acquire))
  {
    if (position_output_armed_)
    {
      core_->set_safety_permit(false, false);
      core_->set_power_permit(false);
      core_->disable_all();
      position_output_armed_ = false;
    }

    return hardware_interface::return_type::OK;
  }

  if (
    ros_to_driver_index_.size() != kExpectedActuatedJointCount ||
    position_command_.size() != kExpectedActuatedJointCount ||
    position_state_.size() != kExpectedActuatedJointCount)
  {
    core_->set_safety_permit(false, false);
    core_->set_power_permit(false);
    core_->disable_all();
    position_output_armed_ = false;
    RCLCPP_ERROR(logger, "Full-23 POSITION write contract count mismatch.");
    return hardware_interface::return_type::ERROR;
  }

  const auto states =
    core_->motor_states();

  if (states.size() != driver_config_.joints.size())
  {
    core_->set_safety_permit(false, false);
    core_->set_power_permit(false);
    core_->disable_all();
    position_output_armed_ = false;
    RCLCPP_ERROR(logger, "DriverCore motor-state count mismatch in full-23 write().");
    return hardware_interface::return_type::ERROR;
  }

  std::vector<MotorCommand> commands(kExpectedActuatedJointCount);

  for (std::size_t ros_index = 0;
       ros_index < ros_to_driver_index_.size();
       ++ros_index)
  {
    const std::size_t driver_index =
      ros_to_driver_index_[ros_index];

    if (
      driver_index >= states.size() ||
      driver_index >= driver_config_.joints.size())
    {
      core_->set_safety_permit(false, false);
      core_->set_power_permit(false);
      core_->disable_all();
      position_output_armed_ = false;
      RCLCPP_ERROR(logger, "Invalid driver index in full-23 POSITION write.");
      return hardware_interface::return_type::ERROR;
    }

    const auto & state = states[driver_index];
    const double q_command = position_command_[ros_index];
    const double q_actual = position_state_[ros_index];

    if (
      !state.feedback_valid ||
      !state.feedback_fresh ||
      !state.communication_online ||
      !std::isfinite(q_actual) ||
      !std::isfinite(q_command))
    {
      if (position_output_armed_)
      {
        core_->set_safety_permit(false, false);
        core_->set_power_permit(false);
        core_->disable_all();
        position_output_armed_ = false;
        RCLCPP_ERROR(
          logger,
          "Full-23 POSITION output inhibited: invalid/stale/offline feedback or command for '%s'.",
          info_.joints[ros_index].name.c_str());
        return hardware_interface::return_type::ERROR;
      }

      // Before initial arm, wait for read() to establish all 23 references.
      return hardware_interface::return_type::OK;
    }

    // TEMP_COMMAND_AGE_DIAGNOSTIC
    //
    // A healthy 50 Hz writer should normally keep command_age_s
    // close to 0-0.02 s. Report a growing age before the existing
    // fault handling executes.
    if (
      position_output_armed_ &&
      state.command_age_s > 0.100)
    {
      RCLCPP_WARN(
        logger,
        "COMMAND_AGE_DIAG: joint='%s' "
        "command_age_s=%.6f "
        "command_fresh=%d "
        "enabled=%d "
        "fault_active=%d "
        "fault_latched=%d.",
        info_.joints[ros_index].name.c_str(),
        state.command_age_s,
        state.command_fresh ? 1 : 0,
        state.enabled ? 1 : 0,
        state.fault_active ? 1 : 0,
        state.fault_latched ? 1 : 0);
    }

    if (state.fault_active || state.fault_latched)
    {
      core_->set_safety_permit(false, false);
      core_->set_power_permit(false);
      core_->disable_all();
      position_output_armed_ = false;
      RCLCPP_ERROR(
        logger,
        "Full-23 POSITION output inhibited: ENCOS actuator fault for '%s': "
        "raw_fault=%u "
        "fault_active=%d "
        "fault_latched=%d "
        "feedback_valid=%d "
        "feedback_fresh=%d "
        "communication_online=%d "
        "command_fresh=%d "
        "feedback_age_s=%.6f "
        "command_age_s=%.6f "
        "timeout_count=%llu "
        "invalid_frame_count=%llu "
        "enabled=%d "
        "control_mode=%d.",
        info_.joints[ros_index].name.c_str(),
        static_cast<unsigned>(state.raw_fault),
        state.fault_active ? 1 : 0,
        state.fault_latched ? 1 : 0,
        state.feedback_valid ? 1 : 0,
        state.feedback_fresh ? 1 : 0,
        state.communication_online ? 1 : 0,
        state.command_fresh ? 1 : 0,
        state.feedback_age_s,
        state.command_age_s,
        static_cast<unsigned long long>(
          state.timeout_count),
        static_cast<unsigned long long>(
          state.invalid_frame_count),
        state.enabled ? 1 : 0,
        static_cast<int>(
          state.control_mode));
      return hardware_interface::return_type::ERROR;
    }

    if (
      !position_output_armed_ &&
      std::abs(q_command - q_actual) > kBumplessArmToleranceRad)
    {
      // Never arm from a discontinuous reference.
      return hardware_interface::return_type::OK;
    }

    MotorCommand command;
    command.mode = ControlMode::position;
    command.position_rad = q_command;
    command.position_is_raw = false;
    command.velocity_rad_s = 0.0;
    command.effort = 0.0;
    command.kp = 0.0;
    command.kd = 0.0;
    command.velocity_limit_rad_s = std::min(
      kQualificationVelocityLimitRadS,
      driver_config_.joints[driver_index].velocity_max_rad_s);
    command.current_limit_a = std::min(
      kQualificationCurrentLimitA,
      driver_config_.joints[driver_index].current_max_a);
    command.sequence = ++command_sequence_;
    command.stamp_ns = core_->monotonic_now_ns();
    command.valid = true;

    std::string error;
    if (!core_->validate_command(driver_index, command, error))
    {
      core_->set_safety_permit(false, false);
      core_->set_power_permit(false);
      core_->disable_all();
      position_output_armed_ = false;
      RCLCPP_ERROR(
        logger,
        "Full-23 POSITION validation failed for '%s': %s",
        info_.joints[ros_index].name.c_str(),
        error.c_str());
      return hardware_interface::return_type::ERROR;
    }

    commands[ros_index] = command;
  }

  if (!position_output_armed_)
  {
    // DriverCore::can_enable() requires these internal permit bits.
    // They are not sourced from E-stop, fall, thermal, or dashboard state.
    core_->set_safety_permit(true, false);
    core_->set_power_permit(true);

    // Submit all 23 validated bumpless commands before enabling any joint.
    for (std::size_t ros_index = 0;
         ros_index < ros_to_driver_index_.size();
         ++ros_index)
    {
      const std::size_t driver_index = ros_to_driver_index_[ros_index];
      std::string error;
      if (!core_->submit_command(driver_index, commands[ros_index], error))
      {
        core_->set_safety_permit(false, false);
        core_->set_power_permit(false);
        core_->disable_all();
        position_output_armed_ = false;
        RCLCPP_ERROR(
          logger,
          "Initial full-23 POSITION submit failed for '%s': %s",
          info_.joints[ros_index].name.c_str(),
          error.c_str());
        return hardware_interface::return_type::ERROR;
      }
    }

    for (std::size_t ros_index = 0;
         ros_index < ros_to_driver_index_.size();
         ++ros_index)
    {
      const std::size_t driver_index = ros_to_driver_index_[ros_index];
      std::string error;
      if (!core_->set_enabled(
            driver_index,
            true,
            ControlMode::position,
            error))
      {
        core_->set_safety_permit(false, false);
        core_->set_power_permit(false);
        core_->disable_all();
        position_output_armed_ = false;

        // FULL23_BOOT_DELAY_TRANSIENT
        // Startup boot delay is an expected wait condition. Returning
        // hardware ERROR here makes ros2_control mark every interface
        // unavailable before the controllers can activate.
        if (error == "ENCOS boot delay not complete")
        {
          return hardware_interface::return_type::OK;
        }

        RCLCPP_ERROR(
          logger,
          "Full-23 POSITION enable failed for '%s': %s",
          info_.joints[ros_index].name.c_str(),
          error.c_str());

        return hardware_interface::return_type::ERROR;
      }
    }

    position_output_armed_ = true;

    RCLCPP_WARN(
      logger,
      "ENCOS FULL-23 POSITION OUTPUT ARMED after bumpless 23-joint baseline. "
      "Qualification caps: velocity <= %.3f rad/s, current <= %.3f A.",
      kQualificationVelocityLimitRadS,
      kQualificationCurrentLimitA);

    return hardware_interface::return_type::OK;
  }

  // Normal steady-state JTC forwarding.
  for (std::size_t ros_index = 0;
       ros_index < ros_to_driver_index_.size();
       ++ros_index)
  {
    const std::size_t driver_index = ros_to_driver_index_[ros_index];

    if (
      !states[driver_index].enabled ||
      states[driver_index].control_mode != ControlMode::position)
    {
      core_->set_safety_permit(false, false);
      core_->set_power_permit(false);
      core_->disable_all();
      position_output_armed_ = false;
      RCLCPP_ERROR(
        logger,
        "ENCOS actuator unexpectedly left POSITION mode: '%s'.",
        info_.joints[ros_index].name.c_str());
      return hardware_interface::return_type::ERROR;
    }

    std::string error;
    if (!core_->submit_command(driver_index, commands[ros_index], error))
    {
      core_->set_safety_permit(false, false);
      core_->set_power_permit(false);
      core_->disable_all();
      position_output_armed_ = false;
      RCLCPP_ERROR(
        logger,
        "Full-23 POSITION submit failed for '%s': %s",
        info_.joints[ros_index].name.c_str(),
        error.c_str());
      return hardware_interface::return_type::ERROR;
    }
  }

  // TEMP_WRITE_DURATION_DIAGNOSTIC
  {
    const std::uint64_t write_function_end_ns =
      core_->monotonic_now_ns();

    if (write_function_end_ns >= write_function_start_ns)
    {
      const double write_duration_ms =
        static_cast<double>(
          write_function_end_ns -
          write_function_start_ns) /
        1.0e6;

      if (write_duration_ms > 100.0)
      {
        RCLCPP_WARN(
          logger,
          "WRITE_DURATION_DIAG: write() execution = %.3f ms.",
          write_duration_ms);
      }
    }
  }

  return hardware_interface::return_type::OK;
}

}  // namespace encos_driver


PLUGINLIB_EXPORT_CLASS(
  encos_driver::EncosSystemInterface,
  hardware_interface::SystemInterface)
