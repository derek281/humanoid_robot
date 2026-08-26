#include "encos_driver/protocol.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>

namespace encos_driver::protocol
{
namespace
{
EncodeError check_id(std::uint16_t id)
{
  return (id == 0U || id > kMaximumMotorId) ? EncodeError::invalid_id : EncodeError::none;
}

bool valid_response_status(std::uint8_t v) { return v <= 3U; }

// ENCOS V1.19 hybrid examples use truncation, not round-to-nearest. For example,
// 0.0 in [-12.5,+12.5] maps to 0x7FFF and KP=20 maps to raw 163.
EncodeError float_to_uint_trunc(
  float value, float minv, float maxv, unsigned bits, std::uint32_t & out)
{
  if (!std::isfinite(value)) return EncodeError::non_finite;
  if (bits == 0U || bits > 31U || minv >= maxv || value < minv || value > maxv) {
    return EncodeError::out_of_range;
  }
  const auto max_raw = (static_cast<std::uint32_t>(1U) << bits) - 1U;
  const double n = (static_cast<double>(value) - minv) /
    (static_cast<double>(maxv) - minv);
  const double raw = n * static_cast<double>(max_raw);
  out = static_cast<std::uint32_t>(raw);  // deliberate truncation
  if (out > max_raw) out = max_raw;
  return EncodeError::none;
}

EncodeError scaled_unsigned(
  float value, float scale, std::uint32_t max_raw, std::uint32_t & out)
{
  if (!std::isfinite(value)) return EncodeError::non_finite;
  if (value < 0.0F || scale <= 0.0F) return EncodeError::out_of_range;
  const double raw = std::lround(static_cast<double>(value) * scale);
  if (raw < 0.0 || raw > max_raw) return EncodeError::out_of_range;
  out = static_cast<std::uint32_t>(raw);
  return EncodeError::none;
}

EncodeError scaled_signed(float value, float scale, std::int16_t & out)
{
  if (!std::isfinite(value)) return EncodeError::non_finite;
  const double raw = std::lround(static_cast<double>(value) * scale);
  if (raw < std::numeric_limits<std::int16_t>::min() ||
      raw > std::numeric_limits<std::int16_t>::max()) {
    return EncodeError::out_of_range;
  }
  out = static_cast<std::int16_t>(raw);
  return EncodeError::none;
}

std::uint32_t float_bits(float v)
{
  static_assert(sizeof(float) == sizeof(std::uint32_t));
  std::uint32_t bits{};
  std::memcpy(&bits, &v, sizeof(bits));
  return bits;
}

float read_be_float(const std::uint8_t * d)
{
  const std::uint32_t bits =
    (static_cast<std::uint32_t>(d[0]) << 24) |
    (static_cast<std::uint32_t>(d[1]) << 16) |
    (static_cast<std::uint32_t>(d[2]) << 8) |
    static_cast<std::uint32_t>(d[3]);
  float value{};
  std::memcpy(&value, &bits, sizeof(value));
  return value;
}

std::uint16_t be_u16(std::uint8_t hi, std::uint8_t lo)
{
  return static_cast<std::uint16_t>(
    (static_cast<std::uint16_t>(hi) << 8) | static_cast<std::uint16_t>(lo));
}

std::int16_t be_i16(std::uint8_t hi, std::uint8_t lo)
{
  return static_cast<std::int16_t>(be_u16(hi, lo));
}

float uint_to_float(std::uint32_t raw, float minv, float maxv, std::uint32_t max_raw)
{
  return minv + static_cast<float>(raw) * (maxv - minv) /
    static_cast<float>(max_raw);
}

float decode_temp(std::uint8_t raw)
{
  // V1.19 section 10.1: raw = actual_temperature * 2 + 50.
  return (static_cast<float>(raw) - 50.0F) / 2.0F;
}

FaultStatus decode_fault(std::uint8_t raw)
{
  // V1.19 section 10 defines codes 0..7, including code 5 = encoder error.
  return {raw, raw <= 7U};
}

EncodeResult current_torque_common(
  std::uint16_t id, std::uint8_t status, float value, AckType ack)
{
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  if (static_cast<std::uint8_t>(ack) > 3U) {
    r.error = EncodeError::invalid_ack;
    return r;
  }
  if (status > 5U) {
    r.error = EncodeError::invalid_status;
    return r;
  }
  std::int16_t raw{};
  if ((r.error = scaled_signed(value, 100.0F, raw)) != EncodeError::none) return r;
  const auto u = static_cast<std::uint16_t>(raw);
  r.frame.can_id = id;
  r.frame.length = 3;
  r.frame.data[0] = static_cast<std::uint8_t>(
    (kCurrentTorqueMode << 5) | (status << 2) | static_cast<std::uint8_t>(ack));
  r.frame.data[1] = static_cast<std::uint8_t>(u >> 8);
  r.frame.data[2] = static_cast<std::uint8_t>(u);
  return r;
}

EncodeResult begin_config(
  std::uint16_t id, std::uint8_t response_status, std::uint8_t code, std::uint8_t length)
{
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  if (!valid_response_status(response_status)) {
    r.error = EncodeError::invalid_ack;
    return r;
  }
  r.frame.can_id = id;
  r.frame.length = length;
  r.frame.data[0] = static_cast<std::uint8_t>(
    (kConfigurationMode << 5) | (response_status & 0x1FU));
  r.frame.data[1] = code;
  return r;
}

void put_u16(CanFrame & f, std::size_t offset, std::uint16_t value)
{
  f.data[offset] = static_cast<std::uint8_t>(value >> 8);
  f.data[offset + 1] = static_cast<std::uint8_t>(value);
}

}  // namespace

EncodeResult encode_hybrid(
  std::uint16_t id, float kp, float kd, float pos, float vel, float torque,
  const HybridRanges & ranges)
{
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  std::uint32_t kpr{}, kdr{}, pr{}, vr{}, tr{};
  if ((r.error = float_to_uint_trunc(kp, ranges.kp_min, ranges.kp_max, 12, kpr)) != EncodeError::none ||
      (r.error = float_to_uint_trunc(kd, ranges.kd_min, ranges.kd_max, 9, kdr)) != EncodeError::none ||
      (r.error = float_to_uint_trunc(pos, ranges.position_min_rad, ranges.position_max_rad, 16, pr)) != EncodeError::none ||
      (r.error = float_to_uint_trunc(vel, ranges.velocity_min_rad_s, ranges.velocity_max_rad_s, 12, vr)) != EncodeError::none ||
      (r.error = float_to_uint_trunc(torque, ranges.torque_min_nm, ranges.torque_max_nm, 12, tr)) != EncodeError::none) {
    return r;
  }
  r.frame.can_id = id;
  r.frame.length = 8;
  r.frame.data = {
    static_cast<std::uint8_t>((kHybridMode << 5) | (kpr >> 7)),
    static_cast<std::uint8_t>(((kpr & 0x7FU) << 1) | (kdr >> 8)),
    static_cast<std::uint8_t>(kdr),
    static_cast<std::uint8_t>(pr >> 8),
    static_cast<std::uint8_t>(pr),
    static_cast<std::uint8_t>(vr >> 4),
    static_cast<std::uint8_t>(((vr & 0x0FU) << 4) | (tr >> 8)),
    static_cast<std::uint8_t>(tr)};
  return r;
}

EncodeResult encode_position(
  std::uint16_t id, float pos_deg, float speed_rpm, float current_a, AckType ack)
{
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  if (!std::isfinite(pos_deg)) {
    r.error = EncodeError::non_finite;
    return r;
  }
  if (static_cast<std::uint8_t>(ack) > 3U) {
    r.error = EncodeError::invalid_ack;
    return r;
  }
  std::uint32_t sr{}, cr{};
  if ((r.error = scaled_unsigned(speed_rpm, 10.0F, 32767U, sr)) != EncodeError::none ||
      (r.error = scaled_unsigned(current_a, 10.0F, 4095U, cr)) != EncodeError::none) {
    return r;
  }
  const auto p = float_bits(pos_deg);
  r.frame.can_id = id;
  r.frame.length = 8;
  r.frame.data[0] = static_cast<std::uint8_t>((kServoPositionMode << 5) | ((p >> 27) & 0x1FU));
  r.frame.data[1] = static_cast<std::uint8_t>(p >> 19);
  r.frame.data[2] = static_cast<std::uint8_t>(p >> 11);
  r.frame.data[3] = static_cast<std::uint8_t>(p >> 3);
  r.frame.data[4] = static_cast<std::uint8_t>(((p & 0x07U) << 5) | ((sr >> 10) & 0x1FU));
  r.frame.data[5] = static_cast<std::uint8_t>(sr >> 2);
  r.frame.data[6] = static_cast<std::uint8_t>(((sr & 0x03U) << 6) | ((cr >> 6) & 0x3FU));
  r.frame.data[7] = static_cast<std::uint8_t>(((cr & 0x3FU) << 2) | static_cast<std::uint8_t>(ack));
  return r;
}

EncodeResult encode_velocity(
  std::uint16_t id, float rpm, float current_a, AckType ack)
{
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  if (!std::isfinite(rpm)) {
    r.error = EncodeError::non_finite;
    return r;
  }
  if (static_cast<std::uint8_t>(ack) > 3U) {
    r.error = EncodeError::invalid_ack;
    return r;
  }
  std::uint32_t cr{};
  if ((r.error = scaled_unsigned(current_a, 10.0F, 65535U, cr)) != EncodeError::none) return r;
  const auto v = float_bits(rpm);
  r.frame.can_id = id;
  r.frame.length = 7;
  r.frame.data[0] = static_cast<std::uint8_t>(
    (kServoVelocityMode << 5) | static_cast<std::uint8_t>(ack));
  r.frame.data[1] = static_cast<std::uint8_t>(v >> 24);
  r.frame.data[2] = static_cast<std::uint8_t>(v >> 16);
  r.frame.data[3] = static_cast<std::uint8_t>(v >> 8);
  r.frame.data[4] = static_cast<std::uint8_t>(v);
  r.frame.data[5] = static_cast<std::uint8_t>(cr >> 8);
  r.frame.data[6] = static_cast<std::uint8_t>(cr);
  return r;
}

EncodeResult encode_current(std::uint16_t id, float current_a, AckType ack)
{
  return current_torque_common(id, 0, current_a, ack);
}

EncodeResult encode_torque(std::uint16_t id, float torque_nm, AckType ack)
{
  return current_torque_common(id, 1, torque_nm, ack);
}

EncodeResult encode_brake_mode(
  std::uint16_t id, BrakeKind kind, float value, AckType ack)
{
  const auto status = static_cast<std::uint8_t>(kind);
  if (status < 2U || status > 4U) {
    EncodeResult r;
    r.error = EncodeError::invalid_status;
    return r;
  }
  // For variable damping, energy dissipation, and electromagnetic brake, the manual
  // says the data value is ignored. We still encode zero unless regenerative current is used.
  return current_torque_common(id, status, value, ack);
}

EncodeResult encode_electromagnetic_brake_via_mode3(std::uint16_t id, bool released)
{
  // V1.19 section 9.1.4 example: 75 00 01 means electromagnetic brake released.
  // The final uint16 field is a brake state, not a current/torque value, so it must
  // not be multiplied by 100.
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  r.frame.can_id = id;
  r.frame.length = 3;
  r.frame.data[0] = static_cast<std::uint8_t>(
    (kCurrentTorqueMode << 5) | (5U << 2) | static_cast<std::uint8_t>(AckType::type1));
  r.frame.data[1] = 0x00;
  r.frame.data[2] = released ? 0x01 : 0x00;
  return r;
}

EncodeResult encode_brake_control(std::uint16_t id, bool released)
{
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  r.frame.can_id = id;
  r.frame.length = 2;
  r.frame.data[0] = static_cast<std::uint8_t>(kBrakeControlMode << 5);  // 0x80
  r.frame.data[1] = released ? 1U : 0U;
  return r;
}

EncodeResult encode_query(std::uint16_t id, Query q)
{
  return encode_query(id, static_cast<std::uint8_t>(q));
}

EncodeResult encode_query(std::uint16_t id, std::uint8_t query_code)
{
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  const bool supported =
    (query_code >= 1U && query_code <= 5U) ||
    (query_code >= 22U && query_code <= 39U);
  if (!supported) {
    r.error = EncodeError::out_of_range;
    return r;
  }
  // V1.19 example uses E1 01 for query-current-position. The low five bits are
  // therefore set to 1 here, matching the released manual example.
  r.frame.can_id = id;
  r.frame.length = 2;
  r.frame.data[0] = static_cast<std::uint8_t>((kQueryMode << 5) | 0x01U);  // 0xE1
  r.frame.data[1] = query_code;
  return r;
}

EncodeResult encode_config_acceleration(
  std::uint16_t id, float accel, std::uint8_t response_status)
{
  auto r = begin_config(id, response_status, 0x01, 4);
  if (!r) return r;
  if (!std::isfinite(accel) || accel < 0.0F || accel > 20.0F) {
    r.error = EncodeError::out_of_range;
    return r;
  }
  const auto raw = static_cast<std::uint16_t>(std::lround(accel * 100.0F));
  put_u16(r.frame, 2, raw);
  return r;
}

EncodeResult encode_config_communication_mode(
  std::uint16_t id, CommunicationMode mode, std::uint8_t response_status)
{
  auto r = begin_config(id, response_status, 0x02, 3);
  if (!r) return r;
  const auto v = static_cast<std::uint8_t>(mode);
  if (v > 2U) {
    r.error = EncodeError::invalid_configuration;
    return r;
  }
  r.frame.data[2] = v;
  return r;
}

EncodeResult encode_config_torque_constant(
  std::uint16_t id, float kt, std::uint8_t response_status)
{
  auto r = begin_config(id, response_status, 0x04, 4);
  if (!r) return r;
  std::uint32_t raw{};
  if ((r.error = scaled_unsigned(kt, 100.0F, 65535U, raw)) != EncodeError::none) return r;
  put_u16(r.frame, 2, static_cast<std::uint16_t>(raw));
  return r;
}

EncodeResult encode_config_can_timeout(
  std::uint16_t id, std::uint16_t timeout_ms, std::uint8_t response_status)
{
  auto r = begin_config(id, response_status, 0x0B, 4);
  if (!r) return r;
  put_u16(r.frame, 2, timeout_ms);
  return r;
}

EncodeResult encode_config_zero_offset_angle(
  std::uint16_t id, float offset_deg, std::uint8_t response_status)
{
  auto r = begin_config(id, response_status, 0x11, 4);
  if (!r) return r;
  std::int16_t raw{};
  if ((r.error = scaled_signed(offset_deg, 100.0F, raw)) != EncodeError::none) return r;
  put_u16(r.frame, 2, static_cast<std::uint16_t>(raw));
  return r;
}

EncodeResult encode_set_zero(std::uint16_t id, std::optional<float> offset_deg)
{
  EncodeResult r;
  if ((r.error = check_id(id)) != EncodeError::none) return r;
  r.frame.can_id = kSpecialCanId;
  r.frame.data[0] = static_cast<std::uint8_t>(id >> 8);
  r.frame.data[1] = static_cast<std::uint8_t>(id);
  r.frame.data[2] = 0x00;
  r.frame.data[3] = 0x03;
  if (!offset_deg) {
    r.frame.length = 4;
    return r;
  }
  std::int16_t raw{};
  if ((r.error = scaled_signed(*offset_deg, 100.0F, raw)) != EncodeError::none) return r;
  r.frame.length = 6;
  put_u16(r.frame, 4, static_cast<std::uint16_t>(raw));
  return r;
}

EncodeResult encode_set_can_id(std::uint16_t old_id, std::uint16_t new_id)
{
  EncodeResult r;
  if ((r.error = check_id(old_id)) != EncodeError::none) return r;
  if ((r.error = check_id(new_id)) != EncodeError::none) return r;
  r.frame.can_id = kSpecialCanId;
  r.frame.length = 6;
  r.frame.data[0] = static_cast<std::uint8_t>(old_id >> 8);
  r.frame.data[1] = static_cast<std::uint8_t>(old_id);
  r.frame.data[2] = 0x00;
  r.frame.data[3] = 0x04;
  r.frame.data[4] = static_cast<std::uint8_t>(new_id >> 8);
  r.frame.data[5] = static_cast<std::uint8_t>(new_id);
  return r;
}

CanFrame encode_reset_can_id()
{
  CanFrame f;
  f.can_id = kSpecialCanId;
  f.length = 6;
  f.data = {0x7F, 0x7F, 0x00, 0x05, 0x7F, 0x7F, 0x00, 0x00};
  return f;
}

CanFrame encode_query_current_id()
{
  CanFrame f;
  f.can_id = kSpecialCanId;
  f.length = 4;
  f.data[0] = 0xFF;
  f.data[1] = 0xFF;
  f.data[2] = 0x00;
  f.data[3] = 0x82;
  return f;
}

DecodeResult decode_qna_feedback(
  const CanFrame & f, float type1_current_min_a, float type1_current_max_a)
{
  DecodeResult r;
  if (f.is_extended) { r.error = DecodeError::extended_frame; return r; }
  if (f.is_remote_request) { r.error = DecodeError::remote_frame; return r; }
  if (f.is_error_frame) { r.error = DecodeError::error_frame; return r; }
  if (f.can_id == 0U || f.can_id >= kSpecialCanId) {
    r.error = DecodeError::invalid_identifier;
    return r;
  }
  if (f.length == 0U) { r.error = DecodeError::wrong_length; return r; }

  r.feedback.motor_id = f.can_id;

  // V1.19 section 9.2 tables also describe an FF FE <config-code> ... response format.
  // Decode it in addition to the Type-4 response from section 10.4.
  if (f.length >= 3U && f.data[0] == 0xFFU && f.data[1] == 0xFEU) {
    ConfigurationResponse x;
    x.fault = {0, true};
    x.configuration_code = f.data[2];
    x.success = true;
    x.legacy_fffe_format = true;
    x.raw_length = f.length;
    x.raw = f.data;
    r.feedback.message_type = MessageType::configuration;
    r.feedback.payload = x;
    return r;
  }

  // V1.19 section 9.1.5 gives B2 <brake-status> as the dedicated brake response.
  if (f.length == 2U && f.data[0] == 0xB2U) {
    BrakeResponse x;
    x.fault = {0, true};
    x.released = f.data[1] != 0U;
    x.legacy_b2_format = true;
    r.feedback.message_type = MessageType::brake;
    r.feedback.payload = x;
    return r;
  }

  const auto type = static_cast<MessageType>(f.data[0] >> 5);
  r.feedback.message_type = type;
  const auto fault = decode_fault(f.data[0] & 0x1FU);

  if (type == MessageType::type1) {
    if (f.length != 8U || !(type1_current_min_a < type1_current_max_a)) {
      r.error = DecodeError::wrong_length;
      return r;
    }
    const auto pr = be_u16(f.data[1], f.data[2]);
    const auto vr = static_cast<std::uint16_t>(
      (static_cast<std::uint16_t>(f.data[3]) << 4) | (f.data[4] >> 4));
    const auto cr = static_cast<std::uint16_t>(
      ((static_cast<std::uint16_t>(f.data[4]) & 0x0FU) << 8) | f.data[5]);
    Type1Feedback x;
    x.fault = fault;
    x.position_rad = uint_to_float(pr, -12.5F, 12.5F, 65535U);
    x.velocity_rad_s = uint_to_float(vr, -18.0F, 18.0F, 4095U);
    x.phase_current_a = uint_to_float(
      cr, type1_current_min_a, type1_current_max_a, 4095U);
    x.motor_temperature_c = decode_temp(f.data[6]);
    x.mos_temperature_c = decode_temp(f.data[7]);
    r.feedback.payload = x;
    return r;
  }

  if (type == MessageType::type2) {
    if (f.length != 8U) { r.error = DecodeError::wrong_length; return r; }
    const float p = read_be_float(&f.data[1]);
    if (!std::isfinite(p)) { r.error = DecodeError::non_finite_value; return r; }
    Type2Feedback x;
    x.fault = fault;
    x.position_deg = p;
    x.phase_current_a = static_cast<float>(be_i16(f.data[5], f.data[6])) / 100.0F;
    x.motor_temperature_c = decode_temp(f.data[7]);
    r.feedback.payload = x;
    return r;
  }

  if (type == MessageType::type3) {
    if (f.length != 8U) { r.error = DecodeError::wrong_length; return r; }
    const float v = read_be_float(&f.data[1]);
    if (!std::isfinite(v)) { r.error = DecodeError::non_finite_value; return r; }
    Type3Feedback x;
    x.fault = fault;
    x.velocity_rpm = v;
    x.phase_current_a = static_cast<float>(be_i16(f.data[5], f.data[6])) / 100.0F;
    x.motor_temperature_c = decode_temp(f.data[7]);
    r.feedback.payload = x;
    return r;
  }

  if (type == MessageType::configuration) {
    if (f.length != 3U || f.data[2] > 1U) {
      r.error = DecodeError::wrong_length;
      return r;
    }
    ConfigurationResponse x;
    x.fault = fault;
    x.configuration_code = f.data[1];
    x.success = f.data[2] == 1U;
    x.raw_length = f.length;
    x.raw = f.data;
    r.feedback.payload = x;
    return r;
  }

  if (type == MessageType::query) {
    if (f.length < 3U || f.length > 8U) {
      r.error = DecodeError::wrong_length;
      return r;
    }
    QueryResponse x;
    x.fault = fault;
    x.query_code = f.data[1];
    x.raw_length = f.length;
    x.raw = f.data;
    const bool supported =
      (x.query_code >= 1U && x.query_code <= 5U) ||
      (x.query_code >= 22U && x.query_code <= 39U);
    if (!supported) {
      r.error = DecodeError::invalid_query_code;
      return r;
    }
    if (x.query_code >= 1U && x.query_code <= 4U) {
      if (f.length != 6U) { r.error = DecodeError::wrong_length; return r; }
      x.value_is_float = true;
      x.float_value = read_be_float(&f.data[2]);
      if (!std::isfinite(x.float_value)) {
        r.error = DecodeError::non_finite_value;
        return r;
      }
    } else if (x.query_code == 5U || x.query_code == 22U || x.query_code == 31U) {
      if (f.length != 4U) { r.error = DecodeError::wrong_length; return r; }
      x.unsigned_value = be_u16(f.data[2], f.data[3]);
    }
    // Other query codes intentionally preserve raw bytes; the manual defines several
    // multi-value and multi-packet formats which should not be collapsed to one scalar.
    r.feedback.payload = x;
    return r;
  }

  if (type == MessageType::brake) {
    if (f.length != 2U) { r.error = DecodeError::wrong_length; return r; }
    BrakeResponse x;
    x.fault = fault;
    x.released = f.data[1] != 0U;
    r.feedback.payload = x;
    return r;
  }

  r.error = DecodeError::unknown_message_type;
  return r;
}

bool special_zero_response_matches(
  const CanFrame & f, std::uint16_t id, bool & success)
{
  if (f.can_id != kSpecialCanId || f.length != 4U) return false;
  if (f.data[0] != static_cast<std::uint8_t>(id >> 8) ||
      f.data[1] != static_cast<std::uint8_t>(id) || f.data[2] != 0x01U) {
    return false;
  }
  if (f.data[3] == 0x03U) { success = true; return true; }
  if (f.data[3] == 0x00U) { success = false; return true; }
  return false;
}

bool special_set_id_response_matches(
  const CanFrame & f, std::uint16_t old_id, std::uint16_t new_id, bool & success)
{
  if (f.can_id != kSpecialCanId || f.length != 4U || f.data[2] != 0x01U) return false;
  if (f.data[3] == 0x04U &&
      f.data[0] == static_cast<std::uint8_t>(new_id >> 8) &&
      f.data[1] == static_cast<std::uint8_t>(new_id)) {
    success = true;
    return true;
  }
  if (f.data[3] == 0x00U &&
      f.data[0] == static_cast<std::uint8_t>(old_id >> 8) &&
      f.data[1] == static_cast<std::uint8_t>(old_id)) {
    success = false;
    return true;
  }
  return false;
}

bool special_reset_id_response_matches(const CanFrame & f)
{
  return f.can_id == kSpecialCanId && f.length == 6U &&
    f.data[0] == 0x7FU && f.data[1] == 0x7FU &&
    f.data[2] == 0x01U && f.data[3] == 0x05U &&
    f.data[4] == 0x7FU && f.data[5] == 0x7FU;
}

std::string encode_error_string(EncodeError e)
{
  switch (e) {
    case EncodeError::none: return "none";
    case EncodeError::invalid_id: return "invalid_id";
    case EncodeError::non_finite: return "non_finite";
    case EncodeError::out_of_range: return "out_of_range";
    case EncodeError::invalid_ack: return "invalid_ack";
    case EncodeError::invalid_status: return "invalid_status";
    case EncodeError::invalid_configuration: return "invalid_configuration";
  }
  return "unknown";
}

std::string decode_error_string(DecodeError e)
{
  switch (e) {
    case DecodeError::none: return "none";
    case DecodeError::extended_frame: return "extended_frame";
    case DecodeError::remote_frame: return "remote_frame";
    case DecodeError::error_frame: return "error_frame";
    case DecodeError::invalid_identifier: return "invalid_identifier";
    case DecodeError::wrong_length: return "wrong_length";
    case DecodeError::unknown_message_type: return "unknown_message_type";
    case DecodeError::non_finite_value: return "non_finite_value";
    case DecodeError::invalid_query_code: return "invalid_query_code";
  }
  return "unknown";
}

std::string fault_string(std::uint8_t raw)
{
  switch (raw) {
    case 0: return "no error";
    case 1: return "motor over-heating";
    case 2: return "motor over-current";
    case 3: return "motor voltage too high";
    case 4: return "motor voltage too low";
    case 5: return "motor encoder error";
    case 6: return "motor brake voltage too high";
    case 7: return "DRV driver error";
    default: return "unknown ENCOS fault";
  }
}

}  // namespace encos_driver::protocol
