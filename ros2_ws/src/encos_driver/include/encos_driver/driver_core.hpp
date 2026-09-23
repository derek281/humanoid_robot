#pragma once

#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <memory>
#include <mutex>
#include <optional>
#include <array>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

#include "encos_driver/protocol.hpp"
#include "encos_driver/socketcan.hpp"

namespace encos_driver
{

enum class ControlMode : std::uint8_t { disabled = 0, hybrid = 1, position = 2, velocity = 3, current = 4, torque = 5 };
enum class MotionState : std::uint8_t
{
  unconfigured = 0, disconnected = 1, booting = 2, connecting = 3, disabled = 4, ready = 5,
  enabling = 6, enabled = 7, stopping = 8, braking = 9, fault = 10, recovering = 11, shutting_down = 12
};

struct JointConfig
{
  std::string name;
  std::string group_name;
  std::string actuator_model{"UNVERIFIED"};
  std::uint16_t actuator_id{0};
  std::size_t bus_index{0};
  int direction{1};
  double position_offset_rad{0.0};
  double position_min_rad{-3.14};
  double position_max_rad{3.14};
  double velocity_max_rad_s{1.0};
  double current_max_a{1.0};
  double torque_max_nm{1.0};
  double torque_constant_nm_per_a{1.4};
  double default_kp{10.0};
  double default_kd{0.2};
  protocol::HybridRanges hybrid_ranges{};
};

struct BusConfig
{
  std::string interface_name;
  std::uint32_t bitrate{1000000};
};

struct DriverConfig
{
  std::vector<BusConfig> buses;
  std::vector<JointConfig> joints;
  double control_rate_hz{100.0};
  std::uint32_t boot_delay_ms{5000};
  std::uint32_t command_timeout_ms{100};
  std::uint32_t feedback_timeout_ms{150};
  std::uint32_t communication_timeout_ms{500};
  std::uint32_t special_timeout_ms{1000};
  std::uint32_t special_quiet_ms{600};
  std::uint32_t tx_inter_frame_gap_us{250};
  std::uint32_t discovery_period_ms{250};
  std::uint32_t discovery_state_timeout_ms{1500};
  bool maintenance_enabled{false};
  bool allow_zero_current_feedback_probe{false};
};

struct MotorCommand
{
  ControlMode mode{ControlMode::disabled};
  double position_rad{0.0};
  // Calibration-only: position_rad is already the ENCOS motor target.
  // Normal JTC commands keep this false.
  bool position_is_raw{false};
  double velocity_rad_s{0.0};
  double effort{0.0};
  double kp{0.0};
  double kd{0.0};
  double velocity_limit_rad_s{0.0};
  double current_limit_a{0.0};
  std::uint64_t sequence{0};
  std::uint64_t stamp_ns{0};
  bool valid{false};
};

struct MotorState
{
  std::string joint_name;
  std::uint16_t actuator_id{0};
  std::string can_interface;
  MotionState motion_state{MotionState::booting};
  ControlMode control_mode{ControlMode::disabled};
  bool enabled{false};
  bool feedback_valid{false};
  bool feedback_fresh{false};
  bool command_fresh{false};
  bool communication_online{false};
  bool fault_active{false};
  bool fault_latched{false};
  std::uint8_t raw_fault{0};

  // True decoded ENCOS motor-side state before ROS calibration transform.
  double raw_position_rad{0.0};
  double raw_velocity_rad_s{0.0};

  double position_rad{0.0};
  double velocity_rad_s{0.0};
  double current_a{0.0};
  double estimated_torque_nm{0.0};
  double motor_temperature_c{0.0};
  double mos_temperature_c{0.0};
  double feedback_age_s{1e9};
  double command_age_s{1e9};
  std::uint64_t rx_count{0};
  std::uint64_t tx_count{0};
  std::uint64_t timeout_count{0};
  std::uint64_t invalid_frame_count{0};
};

struct BusState
{
  std::string interface_name;
  std::uint32_t bitrate{1000000};
  bool link_up{false};
  bool bus_off{false};
  std::uint64_t rx_frames{0};
  std::uint64_t tx_frames{0};
  std::uint64_t rx_errors{0};
  std::uint64_t tx_errors{0};
  std::uint64_t dropped_frames{0};
  double last_rx_age_s{1e9};
  double last_tx_age_s{1e9};
  std::uint32_t assigned_actuator_count{0};
};

struct QueryValue
{
  bool success{false};
  bool value_is_float{false};
  double value{0.0};
  std::uint8_t raw_fault{0};
  std::uint8_t raw_length{0};
  std::array<std::uint8_t, 8> raw{};
  std::string message;
};

struct SpecialResult
{
  bool success{false};
  std::uint8_t raw_response_code{0};
  std::string message;
};

class DriverCore
{
public:
  explicit DriverCore(DriverConfig config);
  ~DriverCore();
  DriverCore(const DriverCore &) = delete;
  DriverCore & operator=(const DriverCore &) = delete;

  bool validate(std::string & error) const;
  bool start(std::string & error);
  void stop() noexcept;
  bool running() const noexcept { return running_.load(); }

  void set_safety_permit(bool permitted, bool estop_active);
  void set_power_permit(bool permitted);

  std::optional<std::size_t> joint_index(const std::string & name) const;
  const DriverConfig & config() const noexcept { return config_; }

  bool validate_command(std::size_t index, const MotorCommand & command, std::string & error) const;
  bool submit_command(std::size_t index, const MotorCommand & command, std::string & error);
  bool can_enable(std::size_t index, std::string & reason) const;
  bool set_enabled(std::size_t index, bool enabled, ControlMode mode, std::string & error);
  void disable_all() noexcept;
  void clear_fault_latches();
  void clear_fault_latches(const std::vector<std::size_t> & indices);

  std::vector<MotorState> motor_states() const;
  std::vector<BusState> bus_states() const;

  QueryValue query(std::size_t index, protocol::Query query, std::chrono::milliseconds timeout);
  SpecialResult set_zero(std::size_t index, std::optional<float> offset_deg, std::chrono::milliseconds timeout);
  SpecialResult set_communication_mode(std::size_t index, protocol::CommunicationMode mode, std::chrono::milliseconds timeout);
  SpecialResult set_can_id(std::size_t index, std::uint16_t new_id, std::chrono::milliseconds timeout);

  std::uint64_t monotonic_now_ns() const;
  bool safety_permitted() const noexcept { return safety_permit_.load(); }
  bool estop_active() const noexcept { return estop_active_.load(); }

private:
  struct RuntimeMotor
  {
    MotorCommand command{};
    MotorState state{};
    std::uint64_t last_feedback_ns{0};
    std::uint64_t last_command_ns{0};
    std::uint64_t last_position_feedback_ns{0};
    std::uint64_t last_velocity_feedback_ns{0};
    bool have_position_feedback{false};
    bool have_velocity_feedback{false};
    bool sent_stop_after_inhibit{false};
    std::uint64_t last_discovery_tx_ns{0};
    std::uint8_t discovery_phase{0};
  };

  struct PendingQuery
  {
    bool active{false}; bool sent{false}; bool done{false};
    std::size_t joint_index{0}; protocol::Query query{protocol::Query::position};
    std::uint64_t deadline_ns{0}; QueryValue result{};
  };

  struct PendingSpecial
  {
    bool active{false}; bool sent{false}; bool ack_received{false}; bool done{false};
    std::size_t joint_index{0}; std::uint8_t operation_code{0}; std::uint16_t new_id{0}; protocol::CanFrame request{};
    std::uint64_t deadline_ns{0}; std::uint64_t quiet_until_ns{0}; SpecialResult result{};
  };

  struct BusRuntime
  {
    BusConfig config;
    std::vector<std::size_t> joints;
    SocketCan can;
    std::thread worker;
    std::atomic<bool> worker_running{false};
    mutable std::mutex io_mutex;
    std::condition_variable io_cv;
    PendingQuery query;
    PendingSpecial special;
    BusState state;
    std::uint64_t last_rx_ns{0};
    std::uint64_t last_tx_ns{0};
  };

  void bus_loop(std::size_t bus_index) noexcept;
  void process_rx(BusRuntime & bus, std::size_t bus_index, std::uint64_t now_ns);
  void update_feedback(std::size_t joint_index, const protocol::DecodedFeedback & feedback, std::uint64_t now_ns);
  protocol::EncodeResult encode_command(std::size_t joint_index, const MotorCommand & command) const;
  bool send_frame(BusRuntime & bus, std::size_t joint_index, const protocol::CanFrame & frame, std::uint64_t now_ns);
  void refresh_ages(std::uint64_t now_ns);
  bool normal_motion_allowed(std::size_t joint_index, std::uint64_t now_ns) const;
  bool wait_for_query(BusRuntime & bus, std::chrono::milliseconds timeout, QueryValue & result);
  bool wait_for_special(BusRuntime & bus, std::chrono::milliseconds timeout, SpecialResult & result);

  DriverConfig config_;
  std::unordered_map<std::string, std::size_t> name_to_index_;
  std::unordered_map<std::uint32_t, std::size_t> address_to_index_;
  mutable std::mutex state_mutex_;
  std::vector<RuntimeMotor> motors_;
  std::vector<std::unique_ptr<BusRuntime>> buses_;
  std::atomic<bool> running_{false};
  std::atomic<bool> safety_permit_{false};
  std::atomic<bool> estop_active_{false};
  std::atomic<bool> power_permit_{true};
  std::uint64_t started_ns_{0};
};

}  // namespace encos_driver
