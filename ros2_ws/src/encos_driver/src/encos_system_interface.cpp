#include "encos_driver/encos_system_interface.hpp"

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

namespace encos_driver
{

namespace
{

struct ExpectedJoint
{
  const char * name;
  const char * group;
  std::uint16_t actuator_id;
  std::size_t bus_index;
};

constexpr std::array<ExpectedJoint, 23> kExpectedJoints{{
  {"left_hip_yaw_joint", "left_leg", 1, 0},
  {"left_hip_roll_joint", "left_leg", 2, 0},
  {"left_hip_pitch_joint", "left_leg", 3, 0},
  {"left_knee_joint", "left_leg", 4, 0},
  {"left_ankle_pitch_joint", "left_leg", 5, 0},
  {"left_ankle_roll_joint", "left_leg", 6, 0},

  {"right_hip_yaw_joint", "right_leg", 7, 1},
  {"right_hip_roll_joint", "right_leg", 8, 1},
  {"right_hip_pitch_joint", "right_leg", 9, 1},
  {"right_knee_joint", "right_leg", 10, 1},
  {"right_ankle_pitch_joint", "right_leg", 11, 1},
  {"right_ankle_roll_joint", "right_leg", 12, 1},

  {"left_shoulder_pitch_joint", "left_arm", 13, 0},
  {"left_shoulder_roll_joint", "left_arm", 14, 0},
  {"left_shoulder_yaw_joint", "left_arm", 15, 0},
  {"left_elbow_joint", "left_arm", 16, 0},

  {"right_shoulder_pitch_joint", "right_arm", 17, 1},
  {"right_shoulder_roll_joint", "right_arm", 18, 1},
  {"right_shoulder_yaw_joint", "right_arm", 19, 1},
  {"right_elbow_joint", "right_arm", 20, 1},

  {"neck_yaw_joint", "head", 21, 0},
  {"neck_pitch_joint", "head", 22, 0},
  {"waist_yaw_joint", "waist", 23, 1},
}};

bool has_interface(
  const std::vector<hardware_interface::InterfaceInfo> & interfaces,
  const std::string & name)
{
  return std::any_of(
    interfaces.begin(),
    interfaces.end(),
    [&name](const hardware_interface::InterfaceInfo & interface_info) {
      return interface_info.name == name;
    });
}

}  // namespace

EncosSystemInterface::~EncosSystemInterface()
{
  if (core_)
  {
    core_->set_safety_permit(false, false);
    core_->set_power_permit(false);
    core_->disable_all();
    core_->stop();
  }
}

void EncosSystemInterface::force_inhibit(
  bool latch,
  const std::string & reason)
{
  if (core_)
  {
    core_->set_safety_permit(false, false);
    core_->set_power_permit(false);
    core_->disable_all();
  }

  test_joint_enabled_ = false;

  if (latch)
  {
    latched_inhibit_ = true;
  }

  if (reason != last_inhibit_reason_)
  {
    const auto logger = rclcpp::get_logger("EncosSystemInterface");

    if (latch)
    {
      RCLCPP_ERROR(
        logger,
        "STAGE 2B LATCHED INHIBIT: %s. Restart hardware to re-arm.",
        reason.c_str());
    }
    else
    {
      RCLCPP_WARN(
        logger,
        "Stage 2B inhibited: %s",
        reason.c_str());
    }

    last_inhibit_reason_ = reason;
  }
}

hardware_interface::CallbackReturn EncosSystemInterface::on_init(
  const hardware_interface::HardwareInfo & info)
{
  if (hardware_interface::SystemInterface::on_init(info) !=
      hardware_interface::CallbackReturn::SUCCESS)
  {
    return hardware_interface::CallbackReturn::ERROR;
  }

  const auto logger = rclcpp::get_logger("EncosSystemInterface");

  if (info_.joints.size() != kExpectedActuatedJointCount)
  {
    RCLCPP_ERROR(
      logger,
      "Expected exactly %zu actuated joints, but ros2_control supplied %zu.",
      kExpectedActuatedJointCount,
      info_.joints.size());
    return hardware_interface::CallbackReturn::ERROR;
  }

  const auto test_it =
    info_.hardware_parameters.find("stage2b_virtual_command_test");
  const auto test_joint_it =
    info_.hardware_parameters.find("stage2b_test_joint");
  const auto can0_it =
    info_.hardware_parameters.find("can0_interface");
  const auto can1_it =
    info_.hardware_parameters.find("can1_interface");

  if (test_it == info_.hardware_parameters.end() ||
      test_it->second != "true")
  {
    RCLCPP_ERROR(
      logger,
      "Stage 2B requires "
      "<param name=\"stage2b_virtual_command_test\">true</param>.");
    return hardware_interface::CallbackReturn::ERROR;
  }

  if (test_joint_it == info_.hardware_parameters.end() ||
      test_joint_it->second != kStage2BJointName)
  {
    RCLCPP_ERROR(
      logger,
      "Stage 2B is restricted to test joint '%s'.",
      kStage2BJointName);
    return hardware_interface::CallbackReturn::ERROR;
  }

  if (can0_it == info_.hardware_parameters.end() ||
      can1_it == info_.hardware_parameters.end())
  {
    RCLCPP_ERROR(
      logger,
      "Stage 2B requires can0_interface and can1_interface parameters.");
    return hardware_interface::CallbackReturn::ERROR;
  }

  // Stronger than the Stage 2A prefix check: this qualification build accepts
  // only these exact virtual interface names.
  if (can0_it->second != "vcan0" || can1_it->second != "vcan1")
  {
    RCLCPP_ERROR(
      logger,
      "STAGE 2B IS VCAN-ONLY. Expected vcan0/vcan1, refusing '%s'/'%s'.",
      can0_it->second.c_str(),
      can1_it->second.c_str());
    return hardware_interface::CallbackReturn::ERROR;
  }

  std::unordered_map<std::string, std::size_t> expected_index;
  expected_index.reserve(kExpectedJoints.size());

  for (std::size_t i = 0; i < kExpectedJoints.size(); ++i)
  {
    expected_index.emplace(kExpectedJoints[i].name, i);
  }

  std::unordered_set<std::string> seen;
  seen.reserve(info_.joints.size());
  ros_to_driver_index_.clear();
  ros_to_driver_index_.reserve(info_.joints.size());

  for (std::size_t ros_index = 0; ros_index < info_.joints.size(); ++ros_index)
  {
    const auto & joint = info_.joints[ros_index];

    if (joint.command_interfaces.size() != 1U ||
        !has_interface(
          joint.command_interfaces,
          hardware_interface::HW_IF_POSITION))
    {
      RCLCPP_ERROR(
        logger,
        "Joint '%s' must expose exactly one command interface: position.",
        joint.name.c_str());
      return hardware_interface::CallbackReturn::ERROR;
    }

    if (!has_interface(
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

    const auto mapping = expected_index.find(joint.name);
    if (mapping == expected_index.end())
    {
      RCLCPP_ERROR(
        logger,
        "Unexpected ros2_control joint '%s'.",
        joint.name.c_str());
      return hardware_interface::CallbackReturn::ERROR;
    }

    if (!seen.emplace(joint.name).second)
    {
      RCLCPP_ERROR(
        logger,
        "Duplicate ros2_control joint '%s'.",
        joint.name.c_str());
      return hardware_interface::CallbackReturn::ERROR;
    }

    ros_to_driver_index_.push_back(mapping->second);

    if (joint.name == kStage2BJointName)
    {
      test_ros_index_ = ros_index;
      test_driver_index_ = mapping->second;
    }
  }

  if (seen.size() != kExpectedJoints.size())
  {
    RCLCPP_ERROR(
      logger,
      "ENCOS joint-name set is incomplete: got %zu unique joints, expected %zu.",
      seen.size(),
      kExpectedJoints.size());
    return hardware_interface::CallbackReturn::ERROR;
  }

  if (test_ros_index_ == kInvalidIndex ||
      test_driver_index_ == kInvalidIndex)
  {
    RCLCPP_ERROR(logger, "Stage 2B test joint mapping was not found.");
    return hardware_interface::CallbackReturn::ERROR;
  }

  const auto & expected_test = kExpectedJoints[test_driver_index_];

  if (expected_test.actuator_id != kStage2BActuatorId ||
      expected_test.bus_index != kStage2BBusIndex)
  {
    RCLCPP_ERROR(
      logger,
      "Stage 2B test mapping mismatch for '%s'.",
      kStage2BJointName);
    return hardware_interface::CallbackReturn::ERROR;
  }

  driver_config_ = DriverConfig{};
  driver_config_.buses = {
    BusConfig{"vcan0", 1000000},
    BusConfig{"vcan1", 1000000},
  };

  driver_config_.control_rate_hz = 100.0;
  driver_config_.boot_delay_ms = 5000;
  driver_config_.command_timeout_ms = 350;
  // Stage 2B VCAN-ONLY qualification timeout.
  //
  // The Robot1 production configuration remains at 150 ms.
  // This wider test-only window prevents Python/WSL scheduling jitter from
  // falsely latching the virtual command-path qualification while still
  // failing closed on sustained simulator/feedback loss.
  driver_config_.feedback_timeout_ms = 500;
  driver_config_.communication_timeout_ms = 500;
  driver_config_.special_timeout_ms = 1200;
  driver_config_.special_quiet_ms = 600;
  driver_config_.tx_inter_frame_gap_us = 150;
  driver_config_.discovery_period_ms = 250;
  driver_config_.discovery_state_timeout_ms = 1500;
  driver_config_.maintenance_enabled = false;
  driver_config_.allow_zero_current_feedback_probe = false;

  driver_config_.joints.clear();
  driver_config_.joints.reserve(kExpectedJoints.size());

  for (const auto & expected : kExpectedJoints)
  {
    JointConfig joint;
    joint.name = expected.name;
    joint.group_name = expected.group;
    joint.actuator_model = "UNVERIFIED";
    joint.actuator_id = expected.actuator_id;
    joint.bus_index = expected.bus_index;

    // These remain the same placeholder values used by Stage 2A and the
    // production-candidate YAML. Physical motion is still prohibited.
    joint.direction = 1;
    joint.position_offset_rad = 0.0;
    joint.position_min_rad = -1.0;
    joint.position_max_rad = 1.0;
    joint.velocity_max_rad_s = 1.0;
    joint.current_max_a = 2.0;
    joint.torque_max_nm = 3.0;
    joint.torque_constant_nm_per_a = 1.0;
    joint.default_kp = 10.0;
    joint.default_kd = 0.2;

    driver_config_.joints.push_back(std::move(joint));
  }

  std::string error;
  DriverCore validation_core(driver_config_);

  if (!validation_core.validate(error))
  {
    RCLCPP_ERROR(
      logger,
      "DriverCore configuration validation failed: %s",
      error.c_str());
    return hardware_interface::CallbackReturn::ERROR;
  }

  const double nan = std::numeric_limits<double>::quiet_NaN();

  position_state_.assign(kExpectedActuatedJointCount, nan);
  velocity_state_.assign(kExpectedActuatedJointCount, nan);
  position_command_.assign(kExpectedActuatedJointCount, nan);

  core_.reset();
  active_ = false;
  baseline_captured_ = false;
  command_test_armed_ = false;
  test_joint_enabled_ = false;
  latched_inhibit_ = false;
  baseline_position_rad_ = 0.0;
  last_accepted_command_rad_ = 0.0;
  command_sequence_ = 0U;
  last_inhibit_reason_.clear();

  RCLCPP_INFO(
    logger,
    "ENCOS Stage 2B initialized: single-joint guarded command test for "
    "%s (ENCOS ID %u, vcan0).",
    kStage2BJointName,
    static_cast<unsigned>(kStage2BActuatorId));

  RCLCPP_WARN(
    logger,
    "STAGE 2B VIRTUAL ONLY: physical can0/can1 are refused; "
    "only %s may be enabled. Robot1 limits_verified remains false.",
    kStage2BJointName);

  return hardware_interface::CallbackReturn::SUCCESS;
}

std::vector<hardware_interface::StateInterface>
EncosSystemInterface::export_state_interfaces()
{
  std::vector<hardware_interface::StateInterface> interfaces;
  interfaces.reserve(kExpectedActuatedJointCount * 2U);

  for (std::size_t i = 0; i < info_.joints.size(); ++i)
  {
    interfaces.emplace_back(
      info_.joints[i].name,
      hardware_interface::HW_IF_POSITION,
      &position_state_[i]);

    interfaces.emplace_back(
      info_.joints[i].name,
      hardware_interface::HW_IF_VELOCITY,
      &velocity_state_[i]);
  }

  return interfaces;
}

std::vector<hardware_interface::CommandInterface>
EncosSystemInterface::export_command_interfaces()
{
  std::vector<hardware_interface::CommandInterface> interfaces;
  interfaces.reserve(kExpectedActuatedJointCount);

  for (std::size_t i = 0; i < info_.joints.size(); ++i)
  {
    interfaces.emplace_back(
      info_.joints[i].name,
      hardware_interface::HW_IF_POSITION,
      &position_command_[i]);
  }

  return interfaces;
}

hardware_interface::CallbackReturn EncosSystemInterface::on_activate(
  const rclcpp_lifecycle::State &)
{
  const auto logger = rclcpp::get_logger("EncosSystemInterface");

  if (core_)
  {
    core_->set_safety_permit(false, false);
    core_->set_power_permit(false);
    core_->disable_all();
    core_->stop();
    core_.reset();
  }

  core_ = std::make_unique<DriverCore>(driver_config_);

  // No command authority during startup.
  core_->set_safety_permit(false, false);
  core_->set_power_permit(false);

  std::string error;

  if (!core_->start(error))
  {
    RCLCPP_ERROR(
      logger,
      "Stage 2B DriverCore start failed: %s",
      error.c_str());
    core_.reset();
    return hardware_interface::CallbackReturn::ERROR;
  }

  core_->set_safety_permit(false, false);
  core_->set_power_permit(false);

  // Keep the non-tested command buffers finite for JTC compatibility. The
  // tested joint is replaced with measured feedback when read() captures the
  // first fresh baseline.
  for (auto & command : position_command_)
  {
    command = 0.0;
  }

  active_ = true;
  baseline_captured_ = false;
  command_test_armed_ = false;
  test_joint_enabled_ = false;
  latched_inhibit_ = false;
  command_sequence_ = 0U;
  last_inhibit_reason_.clear();

  RCLCPP_WARN(
    logger,
    "ENCOS Stage 2B ACTIVE but INHIBITED. Waiting for fresh feedback and "
    "an intentional command departure on %s.",
    kStage2BJointName);

  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn EncosSystemInterface::on_deactivate(
  const rclcpp_lifecycle::State &)
{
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
    "ENCOS Stage 2B deactivated; command authority removed.");

  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::return_type EncosSystemInterface::read(
  const rclcpp::Time &,
  const rclcpp::Duration &)
{
  const double nan = std::numeric_limits<double>::quiet_NaN();

  if (!active_ || !core_ || !core_->running())
  {
    std::fill(position_state_.begin(), position_state_.end(), nan);
    std::fill(velocity_state_.begin(), velocity_state_.end(), nan);
    return hardware_interface::return_type::OK;
  }

  const auto states = core_->motor_states();

  if (states.size() != driver_config_.joints.size())
  {
    force_inhibit(true, "DriverCore motor-state count mismatch");
    return hardware_interface::return_type::ERROR;
  }

  for (std::size_t ros_index = 0;
       ros_index < ros_to_driver_index_.size();
       ++ros_index)
  {
    const std::size_t driver_index = ros_to_driver_index_[ros_index];
    const auto & state = states[driver_index];

    if (state.feedback_valid &&
        state.feedback_fresh &&
        std::isfinite(state.position_rad) &&
        std::isfinite(state.velocity_rad_s))
    {
      position_state_[ros_index] = state.position_rad;
      velocity_state_[ros_index] = state.velocity_rad_s;
    }
    else
    {
      position_state_[ros_index] = nan;
      velocity_state_[ros_index] = nan;
    }
  }

  const auto & test_state = states[test_driver_index_];

  if (!baseline_captured_ &&
      test_state.feedback_valid &&
      test_state.feedback_fresh &&
      test_state.communication_online &&
      !test_state.fault_active &&
      !test_state.fault_latched &&
      std::isfinite(test_state.position_rad) &&
      std::isfinite(test_state.velocity_rad_s))
  {
    baseline_position_rad_ = test_state.position_rad;
    last_accepted_command_rad_ = test_state.position_rad;
    position_command_[test_ros_index_] = test_state.position_rad;
    baseline_captured_ = true;

    RCLCPP_INFO(
      rclcpp::get_logger("EncosSystemInterface"),
      "Stage 2B captured bumpless baseline for %s: %.6f rad. "
      "Command authority remains inhibited.",
      kStage2BJointName,
      baseline_position_rad_);
  }

  return hardware_interface::return_type::OK;
}

hardware_interface::return_type EncosSystemInterface::write(
  const rclcpp::Time &,
  const rclcpp::Duration & period)
{
  if (!active_ || !core_ || !core_->running())
  {
    return hardware_interface::return_type::OK;
  }

  if (latched_inhibit_)
  {
    return hardware_interface::return_type::OK;
  }

  const auto states = core_->motor_states();

  if (states.size() != driver_config_.joints.size())
  {
    force_inhibit(true, "DriverCore motor-state count mismatch in write()");
    return hardware_interface::return_type::ERROR;
  }

  const auto & state = states[test_driver_index_];

  if (!baseline_captured_)
  {
    force_inhibit(false, "waiting for bumpless feedback baseline");
    return hardware_interface::return_type::OK;
  }

  if (!state.feedback_valid ||
      !state.feedback_fresh ||
      !state.communication_online ||
      !std::isfinite(state.position_rad) ||
      !std::isfinite(state.velocity_rad_s))
  {
    force_inhibit(
      command_test_armed_,
      "tested actuator feedback is invalid/stale/offline");
    return hardware_interface::return_type::OK;
  }

  if (state.fault_active || state.fault_latched)
  {
    const std::string reason =
      "tested actuator fault active or latched: "
      "raw_fault=" + std::to_string(static_cast<unsigned>(state.raw_fault)) +
      " fault_active=" + std::to_string(state.fault_active ? 1 : 0) +
      " fault_latched=" + std::to_string(state.fault_latched ? 1 : 0) +
      " feedback_fresh=" + std::to_string(state.feedback_fresh ? 1 : 0) +
      " command_fresh=" + std::to_string(state.command_fresh ? 1 : 0) +
      " feedback_age_s=" + std::to_string(state.feedback_age_s) +
      " command_age_s=" + std::to_string(state.command_age_s) +
      " timeout_count=" + std::to_string(state.timeout_count) +
      " enabled=" + std::to_string(state.enabled ? 1 : 0);

    force_inhibit(true, reason);
    return hardware_interface::return_type::OK;
  }

  const double q_command = position_command_[test_ros_index_];

  if (!std::isfinite(q_command))
  {
    force_inhibit(
      command_test_armed_,
      "non-finite ros2_control position command");
    return hardware_interface::return_type::OK;
  }

  if (std::abs(q_command) > kStage2BAbsPositionLimitRad)
  {
    force_inhibit(true, "command exceeds Stage 2B virtual absolute bound");
    return hardware_interface::return_type::OK;
  }

  const double tracking_error =
    std::abs(q_command - state.position_rad);

  if (tracking_error > kStage2BMaxTrackingErrorRad)
  {
    force_inhibit(true, "command/feedback tracking error exceeds Stage 2B bound");
    return hardware_interface::return_type::OK;
  }

  // Until an actual command departs from the captured measured baseline,
  // global DriverCore permits remain false and no actuator is enabled.
  if (!command_test_armed_ &&
      std::abs(q_command - baseline_position_rad_) <=
        kStage2BStartThresholdRad)
  {
    return hardware_interface::return_type::OK;
  }

  const double dt = period.seconds();

  if (!std::isfinite(dt) || dt <= 0.0 || dt > 0.25)
  {
    force_inhibit(true, "invalid ros2_control write period");
    return hardware_interface::return_type::OK;
  }

  const double command_delta =
    std::abs(q_command - last_accepted_command_rad_);
  const double allowed_delta =
    kStage2BMaxCommandRateRadS * dt +
    kStage2BCommandRateToleranceRad;

  if (command_delta > allowed_delta)
  {
    force_inhibit(true, "command step/rate exceeds Stage 2B bound");
    return hardware_interface::return_type::OK;
  }

  MotorCommand command;
  command.mode = ControlMode::position;
  command.position_rad = q_command;
  command.velocity_rad_s = 0.0;
  command.effort = 0.0;
  command.kp = 0.0;
  command.kd = 0.0;
  command.velocity_limit_rad_s = kStage2BVelocityLimitRadS;
  command.current_limit_a = kStage2BCurrentLimitA;
  command.sequence = ++command_sequence_;
  command.stamp_ns = core_->monotonic_now_ns();
  command.valid = true;

  std::string error;

  if (!core_->validate_command(test_driver_index_, command, error))
  {
    force_inhibit(true, "DriverCore validate_command rejected: " + error);
    return hardware_interface::return_type::OK;
  }

  if (!command_test_armed_)
  {
    // can_enable() requires both permits. No other joint is ever passed to
    // set_enabled(true), so command authority remains restricted to ID 1.
    core_->set_safety_permit(true, false);
    core_->set_power_permit(true);

    if (!core_->submit_command(test_driver_index_, command, error))
    {
      force_inhibit(true, "initial DriverCore submit_command failed: " + error);
      return hardware_interface::return_type::OK;
    }

    if (!core_->set_enabled(
          test_driver_index_,
          true,
          ControlMode::position,
          error))
    {
      force_inhibit(true, "DriverCore set_enabled failed: " + error);
      return hardware_interface::return_type::OK;
    }

    command_test_armed_ = true;
    test_joint_enabled_ = true;

    RCLCPP_WARN(
      rclcpp::get_logger("EncosSystemInterface"),
      "STAGE 2B VIRTUAL COMMAND ARMED: %s / ENCOS ID %u / vcan0 only. "
      "Position mode command path is now active for this virtual actuator.",
      kStage2BJointName,
      static_cast<unsigned>(kStage2BActuatorId));
  }
  else
  {
    if (!state.enabled || state.control_mode != ControlMode::position)
    {
      force_inhibit(
        true,
        "DriverCore unexpectedly left enabled position mode");
      return hardware_interface::return_type::OK;
    }

    if (!core_->submit_command(test_driver_index_, command, error))
    {
      force_inhibit(true, "DriverCore submit_command failed: " + error);
      return hardware_interface::return_type::OK;
    }
  }

  last_accepted_command_rad_ = q_command;
  return hardware_interface::return_type::OK;
}

}  // namespace encos_driver

PLUGINLIB_EXPORT_CLASS(
  encos_driver::EncosSystemInterface,
  hardware_interface::SystemInterface)
