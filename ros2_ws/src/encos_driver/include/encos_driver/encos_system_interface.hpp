#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>
#include <memory>
#include <string>
#include <vector>

#include "encos_driver/driver_core.hpp"
#include "hardware_interface/handle.hpp"
#include "hardware_interface/hardware_info.hpp"
#include "hardware_interface/system_interface.hpp"
#include "rclcpp/macros.hpp"
#include "rclcpp_lifecycle/state.hpp"

namespace encos_driver
{

class EncosSystemInterface final : public hardware_interface::SystemInterface
{
public:
  RCLCPP_SHARED_PTR_DEFINITIONS(EncosSystemInterface)

  ~EncosSystemInterface() override;

  hardware_interface::CallbackReturn on_init(
    const hardware_interface::HardwareInfo & info) override;

  std::vector<hardware_interface::StateInterface>
  export_state_interfaces() override;

  std::vector<hardware_interface::CommandInterface>
  export_command_interfaces() override;

  hardware_interface::CallbackReturn on_activate(
    const rclcpp_lifecycle::State & previous_state) override;

  hardware_interface::CallbackReturn on_deactivate(
    const rclcpp_lifecycle::State & previous_state) override;

  hardware_interface::return_type read(
    const rclcpp::Time & time,
    const rclcpp::Duration & period) override;

  hardware_interface::return_type write(
    const rclcpp::Time & time,
    const rclcpp::Duration & period) override;

private:
  static constexpr std::size_t kExpectedActuatedJointCount = 23U;
  static constexpr std::size_t kInvalidIndex =
    std::numeric_limits<std::size_t>::max();

  // Stage 2B is deliberately restricted to exactly one virtual actuator.
  static constexpr const char * kStage2BJointName = "left_hip_yaw_joint";
  static constexpr std::uint16_t kStage2BActuatorId = 1U;
  static constexpr std::size_t kStage2BBusIndex = 0U;

  // TEST-ONLY limits for vCAN qualification. These are not Robot1 production
  // limits and do not change limits_verified=false in robot1_2usbcan.yaml.
  static constexpr double kStage2BAbsPositionLimitRad = 0.50;
  static constexpr double kStage2BMaxTrackingErrorRad = 0.35;
  static constexpr double kStage2BMaxCommandRateRadS = 0.50;
  static constexpr double kStage2BCommandRateToleranceRad = 0.010;
  static constexpr double kStage2BStartThresholdRad = 0.001;
  static constexpr double kStage2BVelocityLimitRadS = 0.50;
  static constexpr double kStage2BCurrentLimitA = 0.50;

  void force_inhibit(bool latch, const std::string & reason);

  DriverConfig driver_config_;
  std::unique_ptr<DriverCore> core_;

  // ros2_control joint index -> DriverCore/config joint index.
  // Mapping remains name-based because the JTC and ENCOS orders differ.
  std::vector<std::size_t> ros_to_driver_index_;

  std::vector<double> position_state_;
  std::vector<double> velocity_state_;
  std::vector<double> position_command_;

  std::size_t test_ros_index_{kInvalidIndex};
  std::size_t test_driver_index_{kInvalidIndex};

  bool active_{false};
  bool baseline_captured_{false};
  bool command_test_armed_{false};
  bool test_joint_enabled_{false};
  bool latched_inhibit_{false};

  double baseline_position_rad_{0.0};
  double last_accepted_command_rad_{0.0};
  std::uint64_t command_sequence_{0U};
  std::string last_inhibit_reason_;
};

}  // namespace encos_driver
