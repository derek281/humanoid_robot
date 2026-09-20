#include "encos_driver/virtual_encos_system_interface.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <unordered_set>
#include <utility>

#include "hardware_interface/types/hardware_interface_type_values.hpp"
#include "pluginlib/class_list_macros.hpp"
#include "rclcpp/rclcpp.hpp"

namespace encos_driver
{

namespace
{

const std::unordered_set<std::string> kCommandJoints = {
  "left_hip_yaw_joint",
  "left_hip_roll_joint",
  "left_hip_pitch_joint",
  "left_knee_joint",
  "left_ankle_pitch_joint",
  "left_ankle_roll_joint",

  "right_hip_yaw_joint",
  "right_hip_roll_joint",
  "right_hip_pitch_joint",
  "right_knee_joint",
  "right_ankle_pitch_joint",
  "right_ankle_roll_joint",

  "left_shoulder_pitch_joint",
  "left_shoulder_roll_joint",
  "left_shoulder_yaw_joint",
  "left_elbow_joint",

  "right_shoulder_pitch_joint",
  "right_shoulder_roll_joint",
  "right_shoulder_yaw_joint",
  "right_elbow_joint",

  "neck_yaw_joint",
  "neck_pitch_joint",
  "waist_yaw_joint"
};

const std::unordered_set<std::string> kStateOnlyJoints = {
  "left_wrist_yaw_joint",
  "right_wrist_yaw_joint"
};

}  // namespace


hardware_interface::CallbackReturn
VirtualEncosSystemInterface::on_init(
  const hardware_interface::HardwareInfo & info)
{
  if (
    hardware_interface::SystemInterface::on_init(info) !=
    hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  const auto logger =
    rclcpp::get_logger("VirtualEncosSystemInterface");

  /*
   * Robot contract:
   *
   *   state joints   = 25
   *   command joints = 23
   *
   * left_wrist_yaw_joint and right_wrist_yaw_joint
   * are state-only.
   */
  if (info_.joints.size() != 25U)
  {
    RCLCPP_ERROR(
      logger,
      "Expected exactly 25 state joints "
      "(23 command + 2 state-only), received %zu",
      info_.joints.size());

    return hardware_interface::CallbackReturn::ERROR;
  }

  joint_names_.clear();
  commandable_.clear();

  joint_names_.reserve(info_.joints.size());
  commandable_.reserve(info_.joints.size());

  command_joint_count_ = 0U;

  for (const auto & joint : info_.joints)
  {
    const bool is_command_joint =
      kCommandJoints.count(joint.name) == 1U;

    const bool is_state_only_joint =
      kStateOnlyJoints.count(joint.name) == 1U;

    if (!is_command_joint && !is_state_only_joint)
    {
      RCLCPP_ERROR(
        logger,
        "Unexpected joint in virtual ENCOS hardware: %s",
        joint.name.c_str());

      return hardware_interface::CallbackReturn::ERROR;
    }

    /*
     * All 25 joints must expose position + velocity state.
     */
    bool has_position_state = false;
    bool has_velocity_state = false;

    for (
      const auto & state_interface :
      joint.state_interfaces)
    {
      if (
        state_interface.name ==
        hardware_interface::HW_IF_POSITION)
      {
        has_position_state = true;
      }

      if (
        state_interface.name ==
        hardware_interface::HW_IF_VELOCITY)
      {
        has_velocity_state = true;
      }
    }

    if (
      !has_position_state ||
      !has_velocity_state)
    {
      RCLCPP_ERROR(
        logger,
        "Joint %s requires POSITION and VELOCITY "
        "state interfaces",
        joint.name.c_str());

      return hardware_interface::CallbackReturn::ERROR;
    }

    /*
     * 23 ENCOS actuator joints:
     * exactly one position command interface.
     */
    if (is_command_joint)
    {
      if (
        joint.command_interfaces.size() != 1U ||
        joint.command_interfaces[0].name !=
          hardware_interface::HW_IF_POSITION)
      {
        RCLCPP_ERROR(
          logger,
          "Command joint %s must expose exactly one "
          "POSITION command interface",
          joint.name.c_str());

        return hardware_interface::CallbackReturn::ERROR;
      }

      ++command_joint_count_;
    }

    /*
     * Wrist-yaw joints:
     * no command interfaces are permitted.
     */
    if (is_state_only_joint)
    {
      if (!joint.command_interfaces.empty())
      {
        RCLCPP_ERROR(
          logger,
          "State-only joint %s must expose zero "
          "command interfaces",
          joint.name.c_str());

        return hardware_interface::CallbackReturn::ERROR;
      }
    }

    joint_names_.push_back(
      joint.name);

    commandable_.push_back(
      is_command_joint);
  }

  if (!validate_joint_contract())
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  const std::size_t count =
    joint_names_.size();

  position_state_.assign(
    count,
    0.0);

  velocity_state_.assign(
    count,
    0.0);

  position_command_.assign(
    count,
    0.0);

  previous_position_state_.assign(
    count,
    0.0);

  RCLCPP_INFO(
    logger,
    "Initialized Virtual ENCOS ros2_control interface: "
    "25 state joints, 23 position-command joints, "
    "2 state-only wrist-yaw joints");

  return hardware_interface::CallbackReturn::SUCCESS;
}


bool
VirtualEncosSystemInterface::validate_joint_contract() const
{
  const auto logger =
    rclcpp::get_logger("VirtualEncosSystemInterface");

  std::unordered_set<std::string> expected;

  expected.insert(
    kCommandJoints.begin(),
    kCommandJoints.end());

  expected.insert(
    kStateOnlyJoints.begin(),
    kStateOnlyJoints.end());

  const std::unordered_set<std::string> actual(
    joint_names_.begin(),
    joint_names_.end());

  if (actual != expected)
  {
    RCLCPP_ERROR(
      logger,
      "25-state virtual ENCOS joint contract mismatch");

    return false;
  }

  if (command_joint_count_ != 23U)
  {
    RCLCPP_ERROR(
      logger,
      "Expected 23 command joints, received %zu",
      command_joint_count_);

    return false;
  }

  if (joint_names_.size() != 25U)
  {
    RCLCPP_ERROR(
      logger,
      "Expected 25 state joints, received %zu",
      joint_names_.size());

    return false;
  }

  return true;
}


std::vector<hardware_interface::StateInterface>
VirtualEncosSystemInterface::export_state_interfaces()
{
  std::vector<hardware_interface::StateInterface>
    interfaces;

  /*
   * Every one of the 25 joints exports:
   *
   *   position
   *   velocity
   *
   * Total state interfaces = 50.
   */
  interfaces.reserve(
    joint_names_.size() * 2U);

  for (
    std::size_t i = 0U;
    i < joint_names_.size();
    ++i)
  {
    interfaces.emplace_back(
      joint_names_[i],
      hardware_interface::HW_IF_POSITION,
      &position_state_[i]);

    interfaces.emplace_back(
      joint_names_[i],
      hardware_interface::HW_IF_VELOCITY,
      &velocity_state_[i]);
  }

  return interfaces;
}


std::vector<hardware_interface::CommandInterface>
VirtualEncosSystemInterface::export_command_interfaces()
{
  std::vector<hardware_interface::CommandInterface>
    interfaces;

  /*
   * Only the 23 ENCOS actuator joints export
   * command interfaces.
   */
  interfaces.reserve(
    command_joint_count_);

  for (
    std::size_t i = 0U;
    i < joint_names_.size();
    ++i)
  {
    if (!commandable_[i])
    {
      continue;
    }

    interfaces.emplace_back(
      joint_names_[i],
      hardware_interface::HW_IF_POSITION,
      &position_command_[i]);
  }

  return interfaces;
}


hardware_interface::CallbackReturn
VirtualEncosSystemInterface::on_activate(
  const rclcpp_lifecycle::State &)
{
  /*
   * Bumpless transfer:
   *
   * q_ref = q_actual
   *
   * Applied only to the 23 commanded joints.
   */
  for (
    std::size_t i = 0U;
    i < joint_names_.size();
    ++i)
  {
    previous_position_state_[i] =
      position_state_[i];

    velocity_state_[i] = 0.0;

    if (commandable_[i])
    {
      position_command_[i] =
        position_state_[i];
    }
  }

  active_ = true;

  RCLCPP_INFO(
    rclcpp::get_logger(
      "VirtualEncosSystemInterface"),
    "Virtual ENCOS system ACTIVE: "
    "25 states / 23 position commands");

  return hardware_interface::CallbackReturn::SUCCESS;
}


hardware_interface::CallbackReturn
VirtualEncosSystemInterface::on_deactivate(
  const rclcpp_lifecycle::State &)
{
  active_ = false;

  for (
    auto & velocity :
    velocity_state_)
  {
    velocity = 0.0;
  }

  RCLCPP_INFO(
    rclcpp::get_logger(
      "VirtualEncosSystemInterface"),
    "Virtual ENCOS system INACTIVE");

  return hardware_interface::CallbackReturn::SUCCESS;
}


hardware_interface::return_type
VirtualEncosSystemInterface::write(
  const rclcpp::Time &,
  const rclcpp::Duration &)
{
  if (!active_)
  {
    return hardware_interface::return_type::OK;
  }

  /*
   * Validate commands only for the 23
   * commandable ENCOS joints.
   */
  for (
    std::size_t i = 0U;
    i < joint_names_.size();
    ++i)
  {
    if (!commandable_[i])
    {
      continue;
    }

    if (
      !std::isfinite(
        position_command_[i]))
    {
      RCLCPP_ERROR(
        rclcpp::get_logger(
          "VirtualEncosSystemInterface"),
        "Non-finite position command for joint %s",
        joint_names_[i].c_str());

      return hardware_interface::return_type::ERROR;
    }
  }

  return hardware_interface::return_type::OK;
}


hardware_interface::return_type
VirtualEncosSystemInterface::read(
  const rclcpp::Time &,
  const rclcpp::Duration & period)
{
  if (!active_)
  {
    return hardware_interface::return_type::OK;
  }

  const double dt =
    period.seconds();

  if (
    !std::isfinite(dt) ||
    dt <= 0.0)
  {
    return hardware_interface::return_type::OK;
  }

  for (
    std::size_t i = 0U;
    i < position_state_.size();
    ++i)
  {
    previous_position_state_[i] =
      position_state_[i];

    if (commandable_[i])
    {
      /*
       * Ideal virtual ENCOS internal position servo.
       *
       * q_actual(k+1) = q_command(k)
       */
      position_state_[i] =
        position_command_[i];

      velocity_state_[i] =
        (
          position_state_[i] -
          previous_position_state_[i]
        ) / dt;
    }
    else
    {
      /*
       * State-only wrist-yaw joints.
       *
       * Current virtual fixture holds them at their
       * existing state. They are observable but cannot
       * receive position commands.
       */
      velocity_state_[i] = 0.0;
    }
  }

  return hardware_interface::return_type::OK;
}

}  // namespace encos_driver


PLUGINLIB_EXPORT_CLASS(
  encos_driver::VirtualEncosSystemInterface,
  hardware_interface::SystemInterface)
