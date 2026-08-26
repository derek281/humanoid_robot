#pragma once

#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <variant>

namespace encos_driver::protocol
{
// ENCOS Motor Debugging Manual V1.19EAP, section 7.1:
// Classic CAN, 1 Mbit/s, standard 11-bit identifier. 0x7FF is reserved.
constexpr std::uint16_t kSpecialCanId = 0x7FF;
constexpr std::uint16_t kMaximumMotorId = 0x7FE;
constexpr std::uint8_t kHybridMode = 0x00;
constexpr std::uint8_t kServoPositionMode = 0x01;
constexpr std::uint8_t kServoVelocityMode = 0x02;
constexpr std::uint8_t kCurrentTorqueMode = 0x03;
constexpr std::uint8_t kBrakeControlMode = 0x04;
constexpr std::uint8_t kConfigurationMode = 0x06;
constexpr std::uint8_t kQueryMode = 0x07;

struct CanFrame
{
  std::uint16_t can_id{0};
  std::uint8_t length{0};
  std::array<std::uint8_t, 8> data{};
  bool is_extended{false};
  bool is_remote_request{false};
  bool is_error_frame{false};
  bool is_bus_off_error{false};
};

enum class AckType : std::uint8_t { none = 0, type1 = 1, type2 = 2, type3 = 3 };

enum class Query : std::uint8_t
{
  position = 1,
  velocity = 2,
  current = 3,
  power = 4,
  acceleration = 5,
  torque_constant = 22,
  hybrid_kp_range = 23,
  hybrid_kd_range = 24,
  hybrid_position_range = 25,
  hybrid_speed_range = 26,
  hybrid_torque_range = 27,
  hybrid_current_range = 28,
  mcu_uuid = 29,
  version = 30,
  can_timeout = 31,
  current_loop_pi = 32,
  speed_loop_pi = 33,
  position_loop_pd = 34,
  kt_calibration_mode = 35,
  kt_segment_table = 36,
  brake_status = 37,
  zero_offset_angle = 38,
  encoder_angle = 39
};

enum class CommunicationMode : std::uint8_t
{
  classic_can = 0,
  can_fd = 1,
  canopen = 2
};

enum class BrakeKind : std::uint8_t
{
  variable_damping = 2,
  energy_dissipation = 3,
  regenerative = 4
};

// The V1.19 manual explicitly states that hybrid protocol ranges vary by motor model.
// These are only the EC-A4310-P2-36 row from the table on manual page 28 and are
// therefore defaults for bench tests, NOT a universal ENCOS profile.
struct HybridRanges
{
  float kp_min{0.0F};
  float kp_max{500.0F};
  float kd_min{0.0F};
  float kd_max{5.0F};
  float position_min_rad{-12.5F};
  float position_max_rad{12.5F};
  float velocity_min_rad_s{-18.0F};
  float velocity_max_rad_s{18.0F};
  float torque_min_nm{-30.0F};
  float torque_max_nm{30.0F};
  float current_min_a{-30.0F};
  float current_max_a{30.0F};
};

enum class EncodeError : std::uint8_t
{
  none,
  invalid_id,
  non_finite,
  out_of_range,
  invalid_ack,
  invalid_status,
  invalid_configuration
};

struct EncodeResult
{
  CanFrame frame{};
  EncodeError error{EncodeError::none};
  explicit operator bool() const noexcept { return error == EncodeError::none; }
};

EncodeResult encode_hybrid(
  std::uint16_t motor_id, float kp, float kd, float position_rad,
  float velocity_rad_s, float torque_nm, const HybridRanges & ranges = HybridRanges{});
EncodeResult encode_position(
  std::uint16_t motor_id, float position_deg, float speed_limit_rpm,
  float current_limit_a, AckType ack);
EncodeResult encode_velocity(
  std::uint16_t motor_id, float velocity_rpm, float current_limit_a, AckType ack);
EncodeResult encode_current(std::uint16_t motor_id, float current_a, AckType ack);
EncodeResult encode_torque(std::uint16_t motor_id, float torque_nm, AckType ack);
EncodeResult encode_brake_mode(
  std::uint16_t motor_id, BrakeKind kind, float value, AckType ack);
EncodeResult encode_electromagnetic_brake_via_mode3(
  std::uint16_t motor_id, bool released);
EncodeResult encode_brake_control(std::uint16_t motor_id, bool released);

EncodeResult encode_query(std::uint16_t motor_id, Query query);
EncodeResult encode_query(std::uint16_t motor_id, std::uint8_t query_code);

// V1.19 section 9.2 configuration frames (mode 0x06). The low five bits of byte 0
// carry the requested response status; use 1 to request a normal response.
EncodeResult encode_config_acceleration(
  std::uint16_t motor_id, float acceleration_rad_s2, std::uint8_t response_status = 1);
EncodeResult encode_config_communication_mode(
  std::uint16_t motor_id, CommunicationMode mode, std::uint8_t response_status = 1);
EncodeResult encode_config_torque_constant(
  std::uint16_t motor_id, float kt_nm_per_a, std::uint8_t response_status = 1);
EncodeResult encode_config_can_timeout(
  std::uint16_t motor_id, std::uint16_t timeout_ms, std::uint8_t response_status = 1);
EncodeResult encode_config_zero_offset_angle(
  std::uint16_t motor_id, float offset_deg, std::uint8_t response_status = 1);

// 0x7FF special commands, V1.19 sections 7.2-8.1.
EncodeResult encode_set_zero(std::uint16_t motor_id, std::optional<float> offset_deg = std::nullopt);
EncodeResult encode_set_can_id(std::uint16_t old_id, std::uint16_t new_id);
CanFrame encode_reset_can_id();
CanFrame encode_query_current_id();

struct FaultStatus
{
  std::uint8_t raw_code{0};
  bool known{true};
};

struct Type1Feedback
{
  FaultStatus fault{};
  float position_rad{0.0F};
  float velocity_rad_s{0.0F};
  float phase_current_a{0.0F};
  float motor_temperature_c{0.0F};
  float mos_temperature_c{0.0F};
};

struct Type2Feedback
{
  FaultStatus fault{};
  float position_deg{0.0F};
  float phase_current_a{0.0F};
  float motor_temperature_c{0.0F};
};

struct Type3Feedback
{
  FaultStatus fault{};
  float velocity_rpm{0.0F};
  float phase_current_a{0.0F};
  float motor_temperature_c{0.0F};
};

struct ConfigurationResponse
{
  FaultStatus fault{};
  std::uint8_t configuration_code{0};
  bool success{false};
  bool legacy_fffe_format{false};
  std::array<std::uint8_t, 8> raw{};
  std::uint8_t raw_length{0};
};

struct QueryResponse
{
  FaultStatus fault{};
  std::uint8_t query_code{0};
  bool value_is_float{false};
  float float_value{0.0F};
  std::uint16_t unsigned_value{0};
  std::array<std::uint8_t, 8> raw{};
  std::uint8_t raw_length{0};
};

struct BrakeResponse
{
  FaultStatus fault{};
  bool released{false};
  bool legacy_b2_format{false};
};

enum class MessageType : std::uint8_t
{
  type1 = 1,
  type2 = 2,
  type3 = 3,
  configuration = 4,
  query = 5,
  brake = 6
};

using FeedbackPayload = std::variant<
  Type1Feedback, Type2Feedback, Type3Feedback,
  ConfigurationResponse, QueryResponse, BrakeResponse>;

struct DecodedFeedback
{
  std::uint16_t motor_id{0};
  MessageType message_type{MessageType::type1};
  FeedbackPayload payload{Type1Feedback{}};
};

enum class DecodeError : std::uint8_t
{
  none,
  extended_frame,
  remote_frame,
  error_frame,
  invalid_identifier,
  wrong_length,
  unknown_message_type,
  non_finite_value,
  invalid_query_code
};

struct DecodeResult
{
  DecodedFeedback feedback{};
  DecodeError error{DecodeError::none};
  explicit operator bool() const noexcept { return error == DecodeError::none; }
};

DecodeResult decode_qna_feedback(
  const CanFrame & frame,
  float type1_current_min_a = -30.0F,
  float type1_current_max_a = 30.0F);

// Special 0x7FF acknowledgements have different ID rules for zero and set-ID.
bool special_zero_response_matches(
  const CanFrame & frame, std::uint16_t motor_id, bool & success);
bool special_set_id_response_matches(
  const CanFrame & frame, std::uint16_t old_id, std::uint16_t new_id, bool & success);
bool special_reset_id_response_matches(const CanFrame & frame);

std::string encode_error_string(EncodeError error);
std::string decode_error_string(DecodeError error);
std::string fault_string(std::uint8_t raw_fault);

}  // namespace encos_driver::protocol
