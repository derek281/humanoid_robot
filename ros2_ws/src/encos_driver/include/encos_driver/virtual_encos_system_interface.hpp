#pragma once

#include <chrono>
#include <cstddef>
#include <string>
#include <unordered_map>
#include <vector>

#include "hardware_interface/system_interface.hpp"
#include "hardware_interface/types/hardware_interface_return_values.hpp"
#include "hardware_interface/handle.hpp"
#include "hardware_interface/hardware_info.hpp"
#include "rclcpp/macros.hpp"
#include "rclcpp_lifecycle/state.hpp"

namespace encos_driver
{

class VirtualEncosSystemInterface :
  public hardware_interface::SystemInterface
{
public:
  RCLCPP_SHARED_PTR_DEFINITIONS(VirtualEncosSystemInterface)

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
  bool validate_joint_contract() const;

  std::vector<std::string> joint_names_;

  // true  = one of the 23 ENCOS commanded actuator joints
  // false = state-only joint
  std::vector<bool> commandable_;

  std::vector<double> position_state_;
  std::vector<double> velocity_state_;

  // Kept the same size/order as joint_names_.
  // Entries belonging to state-only joints are never exported
  // as command interfaces and are never applied by read().
  std::vector<double> position_command_;

  std::vector<double> previous_position_state_;

  std::size_t command_joint_count_{0U};

  bool active_{false};
};

}  // namespace encos_driver
