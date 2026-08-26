#pragma once

#include <atomic>
#include <cstdint>
#include <functional>
#include <memory>
#include <optional>
#include <mutex>
#include <string>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"
#include "sensor_msgs/msg/joint_state.hpp"
#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "humanoid_control_msgs/msg/joint_impedance_command.hpp"

#include "encos_interfaces/msg/actuator_state_array.hpp"
#include "encos_interfaces/msg/can_bus_state_array.hpp"
#include "encos_interfaces/msg/driver_state.hpp"
#include "encos_interfaces/msg/fault_event.hpp"
#include "encos_interfaces/srv/query_actuator.hpp"
#include "encos_interfaces/srv/recover_faults.hpp"
#include "encos_interfaces/srv/set_can_id.hpp"
#include "encos_interfaces/srv/set_communication_mode.hpp"
#include "encos_interfaces/srv/set_zero.hpp"

#include "encos_driver/driver_core.hpp"

namespace encos_driver
{

class EncosDriverNode final : public rclcpp_lifecycle::LifecycleNode
{
public:
  explicit EncosDriverNode(const rclcpp::NodeOptions & options = rclcpp::NodeOptions());

  using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;
  CallbackReturn on_configure(const rclcpp_lifecycle::State &) override;
  CallbackReturn on_activate(const rclcpp_lifecycle::State &) override;
  CallbackReturn on_deactivate(const rclcpp_lifecycle::State &) override;
  CallbackReturn on_cleanup(const rclcpp_lifecycle::State &) override;
  CallbackReturn on_shutdown(const rclcpp_lifecycle::State &) override;
  CallbackReturn on_error(const rclcpp_lifecycle::State &) override;

private:
  DriverConfig load_config();
  void create_ros_interfaces();
  void destroy_ros_interfaces();

  void safe_impedance_cb(const humanoid_control_msgs::msg::JointImpedanceCommand::SharedPtr msg);
  void watchdog_tick();
  void publish_state();
  void publish_fault_events(const std::vector<MotorState> & states);
  void publish_diagnostics(const std::vector<MotorState> & states, const std::vector<BusState> & buses);
  void reject_command(const std::string & reason);

  bool all_motors_disabled() const;
  std::optional<std::size_t> find_joint_by_address(const std::string & can_interface, std::uint16_t motor_id) const;
  std::vector<std::size_t> select_joints(const std::string & group_name, const std::vector<std::string> & names, std::string & error) const;
  std::uint64_t monotonic_now_ns() const;

  std::unique_ptr<DriverCore> core_;
  std::atomic<bool> active_{false};
  mutable std::mutex lifecycle_mutex_;
  mutable std::mutex command_mutex_;

  std::string safe_command_topic_{"/humanoid/control/joint_impedance_safe"};
  std::string joint_state_topic_{"/joint/state"};
  bool limits_verified_{false};
  bool torque_constants_verified_{false};
  bool maintenance_enabled_{false};
  bool require_all_23_joints_{true};
  bool system_stop_on_any_disabled_joint_{false};
  std::uint32_t safe_command_timeout_ms_{200};
  double state_publish_rate_hz_{25.0};
  std::uint64_t last_valid_safe_command_ns_{0};
  std::uint64_t accepted_command_count_{0};
  std::uint64_t rejected_command_count_{0};
  std::string last_command_reject_reason_;
  std::vector<bool> previous_fault_latched_;
  std::vector<bool> previous_enabled_;
  std::uint64_t fault_event_sequence_{0};
  std::uint64_t state_sequence_{0};

  rclcpp_lifecycle::LifecyclePublisher<sensor_msgs::msg::JointState>::SharedPtr joint_pub_;
  rclcpp_lifecycle::LifecyclePublisher<encos_interfaces::msg::ActuatorStateArray>::SharedPtr actuator_pub_;
  rclcpp_lifecycle::LifecyclePublisher<encos_interfaces::msg::DriverState>::SharedPtr driver_pub_;
  rclcpp_lifecycle::LifecyclePublisher<encos_interfaces::msg::CanBusStateArray>::SharedPtr bus_pub_;
  rclcpp_lifecycle::LifecyclePublisher<encos_interfaces::msg::FaultEvent>::SharedPtr fault_pub_;
  rclcpp_lifecycle::LifecyclePublisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr diagnostics_pub_;

  rclcpp::Subscription<humanoid_control_msgs::msg::JointImpedanceCommand>::SharedPtr safe_impedance_sub_;
  rclcpp::TimerBase::SharedPtr watchdog_timer_;
  rclcpp::TimerBase::SharedPtr publish_timer_;

  rclcpp::Service<encos_interfaces::srv::QueryActuator>::SharedPtr query_srv_;
  rclcpp::Service<encos_interfaces::srv::RecoverFaults>::SharedPtr recover_srv_;
  rclcpp::Service<encos_interfaces::srv::SetCanId>::SharedPtr can_id_srv_;
  rclcpp::Service<encos_interfaces::srv::SetCommunicationMode>::SharedPtr communication_mode_srv_;
  rclcpp::Service<encos_interfaces::srv::SetZero>::SharedPtr set_zero_srv_;
};

}  // namespace encos_driver
