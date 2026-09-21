#pragma once

#include <cstddef>
#include <memory>
#include <vector>

#include "hardware_interface/system_interface.hpp"
#include "hardware_interface/types/hardware_interface_return_values.hpp"
#include "rclcpp_lifecycle/state.hpp"
#include "rclcpp/macros.hpp"

#include "encos_driver/driver_core.hpp"

namespace encos_driver
{

class EncosSystemInterface final
  : public hardware_interface::SystemInterface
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

  DriverConfig driver_config_{};
  std::unique_ptr<DriverCore> core_;

  std::vector<std::size_t> ros_to_driver_index_;

  std::vector<double> position_state_;
  std::vector<double> velocity_state_;

  // Read-only ENCOS auxiliary telemetry.
  // Custom ros2_control state interfaces are visible through
  // /dynamic_joint_states. /joint_states remains unchanged.
  std::vector<double> current_state_;
  std::vector<double> estimated_torque_state_;
  std::vector<double> motor_temperature_state_;
  std::vector<double> mos_temperature_state_;
  std::vector<double> position_command_;

  bool active_{false};

  // Layer 09-10.09: decoded ENCOS feedback before calibration transform.
  std::vector<double> raw_position_;
  std::vector<double> raw_velocity_;
  std::vector<double> raw_current_;

  // Layer 09-10.10: joint-sign current channel.
  // Direction is applied when the calibration table enters C++ runtime.
  std::vector<double> joint_current_;
};

}  // namespace encos_driver
