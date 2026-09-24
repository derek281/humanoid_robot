#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <vector>
#include <cstdint>
#include <mutex>
#include <thread>

#include "hardware_interface/system_interface.hpp"
#include "hardware_interface/types/hardware_interface_return_values.hpp"
#include "rclcpp_lifecycle/state.hpp"
#include "rclcpp/macros.hpp"
#include "rclcpp/executors/single_threaded_executor.hpp"
#include "rclcpp/node.hpp"
#include "std_msgs/msg/float64_multi_array.hpp"

#include "encos_driver/driver_core.hpp"
#include <array>
#include <atomic>
#include <thread>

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

  // FULL23_CONTROLLER_ACTIVATION_GATE_API
  // Arm ENCOS POSITION output only after the 23-joint JTC
  // owns all 23 POSITION command interfaces.
  hardware_interface::return_type prepare_command_mode_switch(
    const std::vector<std::string> & start_interfaces,
    const std::vector<std::string> & stop_interfaces) override;

  hardware_interface::return_type perform_command_mode_switch(
    const std::vector<std::string> & start_interfaces,
    const std::vector<std::string> & stop_interfaces) override;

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

  // Transport-independent decoded ENCOS calibration state.

  std::vector<double> raw_position_state_;

  std::vector<double> raw_velocity_state_;

  std::vector<double> can_number_state_;

  std::vector<double> motor_id_state_;

  std::vector<double> feedback_age_state_;

  std::vector<double> feedback_fresh_state_;

  std::vector<double> communication_online_state_;

  std::vector<double> raw_fault_state_;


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

  // FULL23_POSITION_WRITE_STATE
  // Normal robot motion remains JTC POSITION control.
  std::uint64_t command_sequence_{0U};
  bool position_output_armed_{false};

  // FULL23_CONTROLLER_ACTIVATION_GATE_STATE
  std::atomic<bool> position_command_mode_active_{false};


  // RAW_MOTOR_CALIBRATION_COMMAND_BRIDGE
  //
  // Calibration-only raw POSITION path.
  // Dashboard publishes logical CAN number + motor ID + raw target.
  // EncosSystemInterface remains the only CAN/VCAN owner.
  struct RawCalibrationCommand
  {
    bool valid{false};
    std::size_t can_number{0U};
    std::uint16_t motor_id{0U};
    double raw_target_rad{0.0};
    std::uint64_t request_sequence{0U};
  };

  bool start_raw_calibration_command_bridge();

  void stop_raw_calibration_command_bridge() noexcept;

  void on_raw_calibration_command(
    const std_msgs::msg::Float64MultiArray::SharedPtr msg);

  bool raw_calibration_mode_requested() const;

  hardware_interface::return_type
  write_raw_calibration_position();

  mutable std::mutex raw_calibration_mutex_;
  RawCalibrationCommand raw_calibration_command_{};

  bool raw_calibration_latched_{false};

  std::uint64_t
    raw_calibration_request_sequence_{0U};

  std::uint64_t
    raw_calibration_driver_sequence_{0U};

  std::shared_ptr<rclcpp::Node>
    raw_calibration_node_;

  rclcpp::Subscription<
    std_msgs::msg::Float64MultiArray>::SharedPtr
    raw_calibration_subscription_;

  std::shared_ptr<
    rclcpp::executors::SingleThreadedExecutor>
    raw_calibration_executor_;

  std::thread raw_calibration_thread_;

  bool active_{false};

  // Layer 09-10.09: decoded ENCOS feedback before calibration transform.
  std::vector<double> raw_position_;
  std::vector<double> raw_velocity_;
  std::vector<double> raw_current_;

  // Layer 09-10.10: joint-sign current channel.
  // Direction is applied when the calibration table enters C++ runtime.
  std::vector<double> joint_current_;

  // Layer 09-10.12: non-RT calibration reload.
  static constexpr std::size_t kCalibrationJointCount = 23U;

  bool load_calibration_file_non_rt(std::string & error);
  void calibration_reload_loop();
  void start_calibration_reload_thread();
  void stop_calibration_reload_thread() noexcept;

  std::string calibration_file_path_;
  std::array<std::atomic<int>, kCalibrationJointCount> calibration_direction_;
  std::array<std::atomic<double>, kCalibrationJointCount> calibration_adjust_rad_;
  std::atomic<bool> calibration_reload_stop_{false};
  std::thread calibration_reload_thread_;
};

}  // namespace encos_driver
