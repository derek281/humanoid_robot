#include "encos_driver/encos_system_interface.hpp"
#include "encos_driver/encos_motor_map.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>

#include "hardware_interface/types/hardware_interface_type_values.hpp"
#include "pluginlib/class_list_macros.hpp"
#include "rclcpp/rclcpp.hpp"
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


EncosSystemInterface::~EncosSystemInterface()
{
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

  driver_config_.control_rate_hz = 100.0;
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
    "ENCOS write path is intentionally command-INHIBITED "
    "for Layer 09-10.60E.05A.");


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
    RCLCPP_ERROR(
      logger,
      "DriverCore start failed: %s",
      error.c_str());

    core_.reset();

    return hardware_interface::CallbackReturn::ERROR;
  }

  core_->set_safety_permit(false, false);
  core_->set_power_permit(false);

  active_ = true;

  RCLCPP_INFO(
    logger,
    "ENCOS full-23 feedback backend ACTIVE.");

  RCLCPP_WARN(
    logger,
    "Motor command transmission remains disabled.");

    start_calibration_reload_thread();

return hardware_interface::CallbackReturn::SUCCESS;
}


hardware_interface::CallbackReturn
EncosSystemInterface::on_deactivate(
  const rclcpp_lifecycle::State &)
{
  stop_calibration_reload_thread();

  active_ = false;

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
      raw_position_state_[ros_index] = state.raw_position_rad;
      raw_velocity_state_[ros_index] = state.raw_velocity_rad_s;

      position_state_[ros_index] =
        state.position_rad;
      raw_position_[ros_index] = position_state_[ros_index];
      // Layer 09-10.12 calibrated position: q = direction*q_raw + adjust.
      position_state_[ros_index] =
        static_cast<double>(calibration_direction_[ros_index].load(std::memory_order_acquire)) *
        raw_position_[ros_index] +
        calibration_adjust_rad_[ros_index].load(std::memory_order_acquire);

      velocity_state_[ros_index] =
        state.velocity_rad_s;
      raw_velocity_[ros_index] = velocity_state_[ros_index];
      // Layer 09-10.12 calibrated velocity: v = direction*v_raw.
      velocity_state_[ros_index] =
        static_cast<double>(calibration_direction_[ros_index].load(std::memory_order_acquire)) *
        raw_velocity_[ros_index];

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
      // Bumpless reference initialization only.
      // This value is NOT transmitted in Layer 60E.05A.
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
      raw_position_[ros_index] = position_state_[ros_index];
      // Layer 09-10.12 calibrated position: q = direction*q_raw + adjust.
      position_state_[ros_index] =
        static_cast<double>(calibration_direction_[ros_index].load(std::memory_order_acquire)) *
        raw_position_[ros_index] +
        calibration_adjust_rad_[ros_index].load(std::memory_order_acquire);
      velocity_state_[ros_index] = nan;
      raw_velocity_[ros_index] = velocity_state_[ros_index];
      // Layer 09-10.12 calibrated velocity: v = direction*v_raw.
      velocity_state_[ros_index] =
        static_cast<double>(calibration_direction_[ros_index].load(std::memory_order_acquire)) *
        raw_velocity_[ros_index];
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
}hardware_interface::return_type
EncosSystemInterface::write(
  const rclcpp::Time &,
  const rclcpp::Duration &)
{
  //
  // LAYER 09-10.60E.05A SAFETY BOUNDARY
  //
  // The full 23-joint feedback path is enabled.
  //
  // Absolutely no motor command is transmitted yet.
  //
  // Deliberately absent:
  //
  //   core_->set_safety_permit(true, ...)
  //   core_->set_power_permit(true)
  //   core_->submit_command(...)
  //   core_->set_enabled(..., true, ...)
  //
  (void)position_command_;

  return hardware_interface::return_type::OK;
}

}  // namespace encos_driver


PLUGINLIB_EXPORT_CLASS(
  encos_driver::EncosSystemInterface,
  hardware_interface::SystemInterface)
