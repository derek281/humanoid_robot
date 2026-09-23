#include "encos_driver/driver_core.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace encos_driver
{
namespace
{
constexpr double kPi = 3.14159265358979323846;
constexpr double kTwoPi = 2.0 * kPi;
std::uint32_t address_key(std::size_t bus, std::uint16_t id)
{
  return (static_cast<std::uint32_t>(bus) << 16) | id;
}
}

DriverCore::DriverCore(DriverConfig config) : config_(std::move(config))
{
  motors_.resize(config_.joints.size());
  buses_.reserve(config_.buses.size());
  for (std::size_t i = 0; i < config_.buses.size(); ++i) {
    auto bus = std::make_unique<BusRuntime>();
    bus->config = config_.buses[i];
    bus->state.interface_name = bus->config.interface_name;
    bus->state.bitrate = bus->config.bitrate;
    buses_.push_back(std::move(bus));
  }
  for (std::size_t i = 0; i < config_.joints.size(); ++i) {
    const auto & j = config_.joints[i];
    name_to_index_[j.name] = i;
    address_to_index_[address_key(j.bus_index, j.actuator_id)] = i;
    if (j.bus_index < buses_.size()) buses_[j.bus_index]->joints.push_back(i);
    auto & m = motors_[i];
    m.state.joint_name = j.name;
    m.state.actuator_id = j.actuator_id;
    m.state.can_interface = j.bus_index < config_.buses.size() ? config_.buses[j.bus_index].interface_name : "";
    m.state.motion_state = MotionState::booting;
    m.sent_stop_after_inhibit = true;
  }
  for (auto & b : buses_) b->state.assigned_actuator_count = static_cast<std::uint32_t>(b->joints.size());
}

DriverCore::~DriverCore() { stop(); }

bool DriverCore::validate(std::string & error) const
{
  if (config_.joints.empty()) { error = "no joints configured"; return false; }
  if (config_.buses.empty()) { error = "no CAN buses configured"; return false; }
  if (!(config_.control_rate_hz > 0.0) || !std::isfinite(config_.control_rate_hz)) { error = "invalid control_rate_hz"; return false; }
  if (config_.control_rate_hz > 500.0) { error = "control_rate_hz above 500 Hz is blocked by this USB-CAN profile"; return false; }
  if (config_.tx_inter_frame_gap_us > 5000U) { error = "tx_inter_frame_gap_us is unreasonably large"; return false; }
  std::unordered_map<std::string, bool> names;
  std::unordered_map<std::uint32_t, bool> addresses;
  for (const auto & j : config_.joints) {
    if (j.name.empty()) { error = "empty joint name"; return false; }
    if (j.group_name.empty()) { error = "empty group_name for " + j.name; return false; }
    if (names[j.name]) { error = "duplicate joint name: " + j.name; return false; }
    names[j.name] = true;
    if (j.actuator_id == 0U || j.actuator_id >= protocol::kSpecialCanId) { error = "invalid actuator id for " + j.name; return false; }
    if (j.bus_index >= config_.buses.size()) { error = "invalid bus_index for " + j.name; return false; }
    const auto key = address_key(j.bus_index, j.actuator_id);
    if (addresses[key]) { error = "duplicate (bus,id) address for " + j.name; return false; }
    addresses[key] = true;
    if (j.direction != 1 && j.direction != -1) { error = "direction must be +1 or -1 for " + j.name; return false; }
    if (!std::isfinite(j.position_offset_rad) || !std::isfinite(j.position_min_rad) || !std::isfinite(j.position_max_rad) ||
        !std::isfinite(j.velocity_max_rad_s) || !std::isfinite(j.current_max_a) || !std::isfinite(j.torque_max_nm) ||
        !std::isfinite(j.torque_constant_nm_per_a) || !std::isfinite(j.default_kp) || !std::isfinite(j.default_kd) ||
        j.position_min_rad >= j.position_max_rad || j.velocity_max_rad_s <= 0.0 || j.current_max_a <= 0.0 ||
        j.torque_max_nm <= 0.0 || j.torque_constant_nm_per_a <= 0.0 || j.default_kp < 0.0 || j.default_kp > 500.0 ||
        j.default_kd < 0.0 || j.default_kd > 50.0 ||
        !(j.hybrid_ranges.kp_min < j.hybrid_ranges.kp_max) ||
        !(j.hybrid_ranges.kd_min < j.hybrid_ranges.kd_max) ||
        !(j.hybrid_ranges.position_min_rad < j.hybrid_ranges.position_max_rad) ||
        !(j.hybrid_ranges.velocity_min_rad_s < j.hybrid_ranges.velocity_max_rad_s) ||
        !(j.hybrid_ranges.torque_min_nm < j.hybrid_ranges.torque_max_nm) ||
        !(j.hybrid_ranges.current_min_a < j.hybrid_ranges.current_max_a)) {
      error = "invalid limits/calibration/gains/protocol ranges for " + j.name; return false;
    }
  }
  for (const auto & b : config_.buses) if (b.interface_name.empty()) { error = "empty CAN interface name"; return false; }
  return true;
}

bool DriverCore::start(std::string & error)
{
  if (running_.load()) return true;
  if (!validate(error)) return false;
  for (std::size_t bi = 0; bi < buses_.size(); ++bi) {
    std::vector<std::uint16_t> ids;
    for (auto ji : buses_[bi]->joints) ids.push_back(config_.joints[ji].actuator_id);
    if (!buses_[bi]->can.open(buses_[bi]->config.interface_name, ids, error)) {
      for (auto & b : buses_) b->can.close();
      return false;
    }
    buses_[bi]->state.link_up = true;
  }
  started_ns_ = monotonic_now_ns();
  running_.store(true);
  {
    std::scoped_lock lock(state_mutex_);
    for (auto & m : motors_) m.state.motion_state = MotionState::booting;
  }
  for (std::size_t bi = 0; bi < buses_.size(); ++bi) {
    buses_[bi]->worker_running.store(true);
    buses_[bi]->worker = std::thread(&DriverCore::bus_loop, this, bi);
  }
  return true;
}

void DriverCore::stop() noexcept
{
  if (!running_.exchange(false)) return;
  disable_all();
  for (auto & b : buses_) b->worker_running.store(false);
  for (auto & b : buses_) if (b->worker.joinable()) b->worker.join();
  for (auto & b : buses_) { b->can.close(); b->state.link_up = false; }
}

void DriverCore::set_safety_permit(bool permitted, bool estop)
{
  safety_permit_.store(permitted && !estop);
  estop_active_.store(estop);
  if (!permitted || estop) disable_all();
}
void DriverCore::set_power_permit(bool permitted)
{
  power_permit_.store(permitted);
  if (!permitted) disable_all();
}

std::optional<std::size_t> DriverCore::joint_index(const std::string & name) const
{
  const auto it = name_to_index_.find(name);
  if (it == name_to_index_.end()) return std::nullopt;
  return it->second;
}

bool DriverCore::validate_command(std::size_t i, const MotorCommand & c, std::string & error) const
{
  if (i >= motors_.size()) { error = "joint index out of range"; return false; }
  const auto & cfg = config_.joints[i];
  if (c.mode == ControlMode::disabled || !c.valid) { error = "invalid command mode"; return false; }
  if (!std::isfinite(c.position_rad) || !std::isfinite(c.velocity_rad_s) || !std::isfinite(c.effort) ||
      !std::isfinite(c.kp) || !std::isfinite(c.kd) || !std::isfinite(c.velocity_limit_rad_s) ||
      !std::isfinite(c.current_limit_a)) {
    error = "non-finite command";
    return false;
  }
  // RAW_POSITION_CALIBRATION_VALIDATION
  //
  // During direction/zero discovery, position_rad may intentionally be
  // expressed in motor coordinates. Only POSITION mode may use this.
  // Normal JTC commands remain calibrated joint coordinates.
  if (c.position_is_raw && c.mode != ControlMode::position) {
    error = "raw motor position is valid only in position mode";
    return false;
  }

  if (c.mode == ControlMode::position && c.position_is_raw) {
    constexpr double kRawPositionMinRad = -12.5;
    constexpr double kRawPositionMaxRad = 12.5;

    if (
      c.position_rad < kRawPositionMinRad ||
      c.position_rad > kRawPositionMaxRad)
    {
      error = "raw motor position outside ENCOS calibration window";
      return false;
    }
  } else if (
    (c.mode == ControlMode::position || c.mode == ControlMode::hybrid) &&
    (c.position_rad < cfg.position_min_rad ||
     c.position_rad > cfg.position_max_rad))
  {
    error = "position outside joint software limit";
    return false;
  }
  if (std::abs(c.velocity_rad_s) > cfg.velocity_max_rad_s) {
    error = "velocity outside joint software limit";
    return false;
  }
  if (c.mode == ControlMode::position &&
      (c.velocity_limit_rad_s < 0.0 || c.velocity_limit_rad_s > cfg.velocity_max_rad_s)) {
    error = "position-mode velocity limit outside joint software limit";
    return false;
  }
  if ((c.mode == ControlMode::position || c.mode == ControlMode::velocity) &&
      (c.current_limit_a < 0.0 || c.current_limit_a > cfg.current_max_a)) {
    error = "command current limit outside joint software limit";
    return false;
  }
  if (c.mode == ControlMode::hybrid) {
    const double motor_pos = static_cast<double>(cfg.direction) * (c.position_rad - cfg.position_offset_rad);
    const double motor_vel = static_cast<double>(cfg.direction) * c.velocity_rad_s;
    const double motor_tau = static_cast<double>(cfg.direction) * c.effort;
    if (c.kp < cfg.hybrid_ranges.kp_min || c.kp > cfg.hybrid_ranges.kp_max ||
        c.kd < cfg.hybrid_ranges.kd_min || c.kd > cfg.hybrid_ranges.kd_max ||
        motor_pos < cfg.hybrid_ranges.position_min_rad || motor_pos > cfg.hybrid_ranges.position_max_rad ||
        motor_vel < cfg.hybrid_ranges.velocity_min_rad_s || motor_vel > cfg.hybrid_ranges.velocity_max_rad_s ||
        motor_tau < cfg.hybrid_ranges.torque_min_nm || motor_tau > cfg.hybrid_ranges.torque_max_nm) {
      error = "hybrid command outside configured ENCOS/model or Robot1 limits";
      return false;
    }
  }
  if (c.mode == ControlMode::current && std::abs(c.effort) > cfg.current_max_a) {
    error = "current outside joint software limit";
    return false;
  }
  if ((c.mode == ControlMode::torque || c.mode == ControlMode::hybrid) &&
      std::abs(c.effort) > cfg.torque_max_nm) {
    error = "torque outside joint software limit";
    return false;
  }
  return true;
}

bool DriverCore::submit_command(std::size_t i, const MotorCommand & c, std::string & error)
{
  if (!validate_command(i, c, error)) return false;
  std::scoped_lock lock(state_mutex_);
  motors_[i].command = c;
  motors_[i].last_command_ns = c.stamp_ns;
  return true;
}

bool DriverCore::can_enable(std::size_t i, std::string & reason) const
{
  if (i >= motors_.size()) { reason = "joint index out of range"; return false; }
  const auto now = monotonic_now_ns();
  if (!running_.load()) { reason = "driver core not running"; return false; }
  if (now < started_ns_ + static_cast<std::uint64_t>(config_.boot_delay_ms) * 1000000ULL) { reason = "ENCOS boot delay not complete"; return false; }
  if (!safety_permit_.load()) { reason = "safety permit is false"; return false; }
  if (!power_permit_.load()) { reason = "power permit is false"; return false; }
  std::scoped_lock lock(state_mutex_);
  const auto & m = motors_[i];
  if (!m.state.feedback_valid || !m.have_position_feedback || !m.have_velocity_feedback) {
    reason = "fresh position and velocity feedback required before enable";
    return false;
  }
  const auto discovery_timeout_ns = static_cast<std::uint64_t>(config_.discovery_state_timeout_ms) * 1000000ULL;
  if (m.last_position_feedback_ns == 0U || m.last_velocity_feedback_ns == 0U ||
      now - m.last_position_feedback_ns > discovery_timeout_ns ||
      now - m.last_velocity_feedback_ns > discovery_timeout_ns) {
    reason = "pre-enable position/velocity feedback is stale";
    return false;
  }
  if (m.state.fault_active || m.state.fault_latched) { reason = "actuator fault active or latched"; return false; }
  const auto & cfg = config_.joints[i];

  // RAW_POSITION_CALIBRATION_ENABLE
  //
  // Raw calibration must not depend on direction/zero that are being
  // discovered. Existing safety permit, power permit, fresh feedback and
  // fault checks above remain mandatory.
  const bool raw_position_calibration =
    m.command.valid &&
    m.command.mode == ControlMode::position &&
    m.command.position_is_raw;

  if (raw_position_calibration) {
    constexpr double kRawPositionMinRad = -12.5;
    constexpr double kRawPositionMaxRad = 12.5;

    if (
      !std::isfinite(m.state.raw_position_rad) ||
      m.state.raw_position_rad < kRawPositionMinRad ||
      m.state.raw_position_rad > kRawPositionMaxRad)
    {
      reason = "raw motor position unavailable/outside calibration window";
      return false;
    }
  } else if (
    m.state.position_rad < cfg.position_min_rad ||
    m.state.position_rad > cfg.position_max_rad)
  {
    reason = "measured position outside software limit";
    return false;
  }
  return true;
}

bool DriverCore::set_enabled(std::size_t i, bool enabled, ControlMode mode, std::string & error)
{
  if (i >= motors_.size()) { error = "joint index out of range"; return false; }
  if (enabled) {
    if (!can_enable(i, error)) return false;
    std::scoped_lock lock(state_mutex_);
    auto & m = motors_[i];
    if (!m.command.valid || m.command.mode != mode) {
      error = "a validated command must be submitted before enabling";
      return false;
    }
    m.state.motion_state = MotionState::enabling;
    m.state.control_mode = mode;
    m.state.enabled = true;
    m.state.motion_state = MotionState::enabled;
    m.sent_stop_after_inhibit = true;
    return true;
  }
  std::scoped_lock lock(state_mutex_);
  auto & m = motors_[i];
  const bool was_enabled = m.state.enabled;
  m.state.enabled = false;
  m.state.control_mode = ControlMode::disabled;
  m.state.motion_state = MotionState::disabled;
  m.command.valid = false;
  if (was_enabled) m.sent_stop_after_inhibit = false;
  return true;
}

void DriverCore::disable_all() noexcept
{
  std::scoped_lock lock(state_mutex_);
  for (auto & m : motors_) {
    const bool was = m.state.enabled;
    m.state.enabled = false;
    m.state.control_mode = ControlMode::disabled;
    if (m.state.motion_state != MotionState::fault) m.state.motion_state = MotionState::disabled;
    m.command.valid = false;
    if (was) m.sent_stop_after_inhibit = false;
  }
}

void DriverCore::clear_fault_latches()
{
  std::scoped_lock lock(state_mutex_);
  for (auto & m : motors_) if (!m.state.fault_active) m.state.fault_latched = false;
}

void DriverCore::clear_fault_latches(const std::vector<std::size_t> & indices)
{
  std::scoped_lock lock(state_mutex_);
  for (const auto i : indices) {
    if (i < motors_.size() && !motors_[i].state.fault_active) motors_[i].state.fault_latched = false;
  }
}

std::vector<MotorState> DriverCore::motor_states() const
{
  const_cast<DriverCore *>(this)->refresh_ages(monotonic_now_ns());
  std::scoped_lock lock(state_mutex_);
  std::vector<MotorState> out; out.reserve(motors_.size());
  for (const auto & m : motors_) out.push_back(m.state);
  return out;
}

std::vector<BusState> DriverCore::bus_states() const
{
  const auto now = monotonic_now_ns();
  std::vector<BusState> out; out.reserve(buses_.size());
  for (const auto & bp : buses_) {
    std::scoped_lock lock(bp->io_mutex);
    auto s = bp->state;
    if (bp->last_rx_ns) s.last_rx_age_s = static_cast<double>(now - bp->last_rx_ns) / 1e9;
    if (bp->last_tx_ns) s.last_tx_age_s = static_cast<double>(now - bp->last_tx_ns) / 1e9;
    out.push_back(s);
  }
  return out;
}

QueryValue DriverCore::query(std::size_t i, protocol::Query q, std::chrono::milliseconds timeout)
{
  QueryValue result;
  if (i >= motors_.size()) { result.message = "joint index out of range"; return result; }
  auto & bus = *buses_[config_.joints[i].bus_index];
  {
    std::unique_lock lock(bus.io_mutex);
    if (bus.special.active || bus.query.active) { result.message = "bus already has a pending maintenance/query transaction"; return result; }
    bus.query = {}; bus.query.active = true; bus.query.joint_index = i; bus.query.query = q;
    bus.query.deadline_ns = monotonic_now_ns() + static_cast<std::uint64_t>(timeout.count()) * 1000000ULL;
  }
  if (!wait_for_query(bus, timeout, result)) result.message = result.message.empty() ? "query timeout" : result.message;
  return result;
}

SpecialResult DriverCore::set_zero(std::size_t i, std::optional<float> offset_deg, std::chrono::milliseconds timeout)
{
  SpecialResult result;
  if (!config_.maintenance_enabled) { result.message = "maintenance.enabled is false"; return result; }
  if (i >= motors_.size()) { result.message = "joint index out of range"; return result; }
  {
    std::scoped_lock lock(state_mutex_);
    const auto & m = motors_[i];
    if (m.state.enabled) { result.message = "actuator must be disabled"; return result; }
    const auto now = monotonic_now_ns();
    const auto discovery_timeout_ns = static_cast<std::uint64_t>(config_.discovery_state_timeout_ms) * 1000000ULL;
    if (!m.state.feedback_valid || !m.have_position_feedback || !m.have_velocity_feedback ||
        m.last_position_feedback_ns == 0U || m.last_velocity_feedback_ns == 0U ||
        now - m.last_position_feedback_ns > discovery_timeout_ns ||
        now - m.last_velocity_feedback_ns > discovery_timeout_ns ||
        std::abs(m.state.velocity_rad_s) > 0.02) {
      result.message = "fresh stationary position/velocity feedback required";
      return result;
    }
    if (m.state.fault_active) { result.message = "actuator fault active"; return result; }
  }
  auto & bus = *buses_[config_.joints[i].bus_index];
  {
    std::unique_lock lock(bus.io_mutex);
    if (bus.special.active || bus.query.active) { result.message = "bus transaction already active"; return result; }
    bus.special = {}; bus.special.active = true; bus.special.joint_index = i; bus.special.operation_code = 0x03;
    const auto enc = protocol::encode_set_zero(config_.joints[i].actuator_id, offset_deg);
    if (!enc) { result.message = "failed to encode set-zero frame: " + protocol::encode_error_string(enc.error); return result; }
    bus.special.request = enc.frame;
    bus.special.deadline_ns = monotonic_now_ns() + static_cast<std::uint64_t>(timeout.count()) * 1000000ULL;
  }
  wait_for_special(bus, timeout + std::chrono::milliseconds(config_.special_quiet_ms), result);
  return result;
}

SpecialResult DriverCore::set_communication_mode(std::size_t i, protocol::CommunicationMode mode, std::chrono::milliseconds timeout)
{
  SpecialResult result;
  if (!config_.maintenance_enabled) { result.message = "maintenance.enabled is false"; return result; }
  if (i >= motors_.size()) { result.message = "joint index out of range"; return result; }
  { std::scoped_lock lock(state_mutex_); if (motors_[i].state.enabled) { result.message = "actuator must be disabled"; return result; } }
  auto & bus = *buses_[config_.joints[i].bus_index];
  {
    std::unique_lock lock(bus.io_mutex);
    if (bus.special.active || bus.query.active) { result.message = "bus transaction already active"; return result; }
    const auto enc = protocol::encode_config_communication_mode(config_.joints[i].actuator_id, mode, 1);
    if (!enc) { result.message = "failed to encode communication-mode configuration: " + protocol::encode_error_string(enc.error); return result; }
    bus.special = {}; bus.special.active = true; bus.special.joint_index = i; bus.special.operation_code = 0x02;
    bus.special.request = enc.frame;
    bus.special.deadline_ns = monotonic_now_ns() + static_cast<std::uint64_t>(timeout.count()) * 1000000ULL;
  }
  wait_for_special(bus, timeout + std::chrono::milliseconds(config_.special_quiet_ms), result);
  return result;
}

SpecialResult DriverCore::set_can_id(std::size_t i, std::uint16_t new_id, std::chrono::milliseconds timeout)
{
  SpecialResult result;
  if (!config_.maintenance_enabled) { result.message = "maintenance.enabled is false"; return result; }
  if (i >= motors_.size() || new_id == 0U || new_id >= protocol::kSpecialCanId) { result.message = "invalid joint/new CAN ID"; return result; }
  { std::scoped_lock lock(state_mutex_); if (motors_[i].state.enabled) { result.message = "actuator must be disabled"; return result; } }
  const auto old_id = config_.joints[i].actuator_id;
  const auto bus_index = config_.joints[i].bus_index;
  if (new_id == old_id) { result.message = "new CAN ID equals current ID"; return result; }
  for (std::size_t j = 0; j < config_.joints.size(); ++j) {
    if (j != i && config_.joints[j].bus_index == bus_index && config_.joints[j].actuator_id == new_id) {
      result.message = "new CAN ID collides with another configured actuator on the same bus"; return result;
    }
  }
  auto & bus = *buses_[bus_index];
  {
    std::unique_lock lock(bus.io_mutex);
    if (bus.special.active || bus.query.active) { result.message = "bus transaction already active"; return result; }
    const auto enc = protocol::encode_set_can_id(old_id, new_id);
    if (!enc) { result.message = "failed to encode set-CAN-ID frame: " + protocol::encode_error_string(enc.error); return result; }
    bus.special = {}; bus.special.active = true; bus.special.joint_index = i; bus.special.operation_code = 0x04; bus.special.new_id = new_id;
    bus.special.request = enc.frame;
    bus.special.deadline_ns = monotonic_now_ns() + static_cast<std::uint64_t>(timeout.count()) * 1000000ULL;
  }
  wait_for_special(bus, timeout + std::chrono::milliseconds(config_.special_quiet_ms), result);
  if (result.success) result.message = "CAN ID changed on hardware; update YAML and restart driver before motion";
  return result;
}

std::uint64_t DriverCore::monotonic_now_ns() const
{
  return static_cast<std::uint64_t>(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());
}

protocol::EncodeResult DriverCore::encode_command(std::size_t i, const MotorCommand & c) const
{
  const auto & j = config_.joints[i];
  // RAW_POSITION_CALIBRATION_ENCODING
  // Normal: q_raw = direction * (q_joint - offset)
  // Calibration: q_raw is supplied directly.
  const double motor_pos =
    (c.mode == ControlMode::position && c.position_is_raw) ?
    c.position_rad :
    static_cast<double>(j.direction) *
    (c.position_rad - j.position_offset_rad);
  const double motor_vel = static_cast<double>(j.direction) * c.velocity_rad_s;
  const double motor_effort = static_cast<double>(j.direction) * c.effort;
  const auto ack = protocol::AckType::type1;
  switch (c.mode) {
    case ControlMode::hybrid:
      return protocol::encode_hybrid(j.actuator_id, static_cast<float>(c.kp), static_cast<float>(c.kd), static_cast<float>(motor_pos), static_cast<float>(motor_vel), static_cast<float>(motor_effort), j.hybrid_ranges);
    case ControlMode::position: {
      const double pos_deg = motor_pos * 180.0 / kPi;
      const double rpm = std::abs(c.velocity_limit_rad_s) * 60.0 / kTwoPi;
      return protocol::encode_position(j.actuator_id, static_cast<float>(pos_deg), static_cast<float>(rpm), static_cast<float>(std::abs(c.current_limit_a)), ack);
    }
    case ControlMode::velocity: {
      const double rpm = motor_vel * 60.0 / kTwoPi;
      return protocol::encode_velocity(j.actuator_id, static_cast<float>(rpm), static_cast<float>(std::abs(c.current_limit_a)), ack);
    }
    case ControlMode::current:
      return protocol::encode_current(j.actuator_id, static_cast<float>(motor_effort), ack);
    case ControlMode::torque:
      return protocol::encode_torque(j.actuator_id, static_cast<float>(motor_effort), ack);
    default: { protocol::EncodeResult r; r.error = protocol::EncodeError::invalid_status; return r; }
  }
}

bool DriverCore::send_frame(BusRuntime & bus, std::size_t ji, const protocol::CanFrame & f, std::uint64_t now)
{
  // USB-CAN adapters can add host-side burst/jitter. Keep the CAN bitrate at 1 Mbit/s,
  // but optionally pace host TX frames so a six-motor cycle is not emitted as one burst.
  if (config_.tx_inter_frame_gap_us > 0U) {
    std::uint64_t last_tx = 0;
    {
      std::scoped_lock io_lock(bus.io_mutex);
      last_tx = bus.last_tx_ns;
    }
    if (last_tx != 0U) {
      const auto gap_ns = static_cast<std::uint64_t>(config_.tx_inter_frame_gap_us) * 1000ULL;
      const auto current = monotonic_now_ns();
      if (current < last_tx + gap_ns) {
        std::this_thread::sleep_for(std::chrono::nanoseconds(last_tx + gap_ns - current));
      }
    }
  }

  std::string err;
  if (!bus.can.send(f, err)) {
    std::scoped_lock io_lock(bus.io_mutex);
    bus.state.tx_errors++;
    return false;
  }
  const auto sent_ns = monotonic_now_ns();
  {
    std::scoped_lock io_lock(bus.io_mutex);
    bus.state.tx_frames++;
    bus.last_tx_ns = sent_ns;
  }
  if (ji < motors_.size()) {
    std::scoped_lock lock(state_mutex_);
    motors_[ji].state.tx_count++;
  }
  (void)now;
  return true;
}

void DriverCore::process_rx(BusRuntime & bus, std::size_t bi, std::uint64_t now)
{
  for (int count = 0; count < 128; ++count) {
    protocol::CanFrame f; bool got = false; std::string err;
    if (!bus.can.receive(f, got, err)) {
      { std::scoped_lock io_lock(bus.io_mutex); bus.state.rx_errors++; }
      disable_all();
      break;
    }
    if (!got) break;
    { std::scoped_lock io_lock(bus.io_mutex); bus.state.rx_frames++; bus.last_rx_ns = now; }

    if (f.is_error_frame) {
      {
        std::scoped_lock io_lock(bus.io_mutex);
        bus.state.rx_errors++;
        if (f.is_bus_off_error) bus.state.bus_off = true;
      }
      disable_all();
      continue;
    }

    if (f.can_id == protocol::kSpecialCanId) {
      std::unique_lock io_lock(bus.io_mutex);
      if (bus.special.active && bus.special.sent) {
        bool matched = false;
        bool success = false;
        const auto ji = bus.special.joint_index;
        const auto id = config_.joints[ji].actuator_id;
        if (bus.special.operation_code == 0x03U) {
          matched = protocol::special_zero_response_matches(f, id, success);
        } else if (bus.special.operation_code == 0x04U) {
          matched = protocol::special_set_id_response_matches(f, id, bus.special.new_id, success);
        }
        if (matched) {
          bus.special.ack_received = true;
          bus.special.result.success = success;
          bus.special.result.raw_response_code = f.length > 3U ? f.data[3] : 0U;
          bus.special.result.message = success ? "ENCOS maintenance command acknowledged" : "ENCOS maintenance command returned failure";
          bus.io_cv.notify_all();
        }
      }
      continue;
    }

    float type1_current_min = -30.0F;
    float type1_current_max = 30.0F;
    const auto mapped = address_to_index_.find(address_key(bi, f.can_id));
    if (mapped != address_to_index_.end()) {
      type1_current_min = config_.joints[mapped->second].hybrid_ranges.current_min_a;
      type1_current_max = config_.joints[mapped->second].hybrid_ranges.current_max_a;
    }
    const auto dec = protocol::decode_qna_feedback(f, type1_current_min, type1_current_max);
    if (!dec) {
      const auto it = address_to_index_.find(address_key(bi, f.can_id));
      if (it != address_to_index_.end()) { std::scoped_lock lock(state_mutex_); motors_[it->second].state.invalid_frame_count++; }
      continue;
    }

    if (dec.feedback.message_type == protocol::MessageType::configuration) {
      std::unique_lock io_lock(bus.io_mutex);
      if (bus.special.active && bus.special.sent && bus.special.operation_code == 0x02U &&
          bus.special.joint_index < config_.joints.size() &&
          config_.joints[bus.special.joint_index].actuator_id == dec.feedback.motor_id) {
        const auto & cr = std::get<protocol::ConfigurationResponse>(dec.feedback.payload);
        if (cr.configuration_code == 0x02U) {
          bus.special.ack_received = true;
          bus.special.result.success = cr.success;
          bus.special.result.raw_response_code = cr.configuration_code;
          bus.special.result.message = cr.success ?
            "communication-mode configuration acknowledged; restart motor for mode change to take effect" :
            "communication-mode configuration failed";
          bus.io_cv.notify_all();
        }
      }
    }

    if (dec.feedback.message_type == protocol::MessageType::query) {
      std::unique_lock io_lock(bus.io_mutex);
      if (bus.query.active && bus.query.sent && bus.query.joint_index < config_.joints.size() &&
          config_.joints[bus.query.joint_index].actuator_id == dec.feedback.motor_id) {
        const auto & qr = std::get<protocol::QueryResponse>(dec.feedback.payload);
        if (qr.query_code == static_cast<std::uint8_t>(bus.query.query)) {
          bus.query.result.success = true;
          bus.query.result.value_is_float = qr.value_is_float;
          bus.query.result.value = qr.value_is_float ? qr.float_value : qr.unsigned_value;
          bus.query.result.raw_fault = qr.fault.raw_code;
          bus.query.result.raw_length = qr.raw_length;
          bus.query.result.raw = qr.raw;
          bus.query.result.message = "query response received (raw bytes preserved for multi-value queries)";
          bus.query.done = true; bus.query.active = false; bus.io_cv.notify_all();
        }
      }
    }

    const auto it = address_to_index_.find(address_key(bi, dec.feedback.motor_id));
    if (it != address_to_index_.end()) update_feedback(it->second, dec.feedback, now);
  }
}

void DriverCore::update_feedback(std::size_t i, const protocol::DecodedFeedback & f, std::uint64_t now)
{
  const auto & cfg = config_.joints[i];
  std::scoped_lock lock(state_mutex_);
  auto & m = motors_[i];
  m.last_feedback_ns = now;
  m.state.communication_online = true;
  m.state.rx_count++;
  if (f.message_type == protocol::MessageType::type1) {
    const auto & x = std::get<protocol::Type1Feedback>(f.payload);
    // Preserve true motor-side feedback for hardware calibration.
    // ROS position/velocity remain calibrated control coordinates.
    m.state.raw_position_rad = x.position_rad;
    m.state.raw_velocity_rad_s = x.velocity_rad_s;

    m.state.position_rad = static_cast<double>(cfg.direction) * x.position_rad + cfg.position_offset_rad;
    m.state.velocity_rad_s = static_cast<double>(cfg.direction) * x.velocity_rad_s;
    m.state.current_a = x.phase_current_a;
    m.state.estimated_torque_nm = static_cast<double>(cfg.direction) * x.phase_current_a * cfg.torque_constant_nm_per_a;
    m.state.motor_temperature_c = x.motor_temperature_c;
    m.state.mos_temperature_c = x.mos_temperature_c;
    m.state.raw_fault = x.fault.raw_code;
    m.state.fault_active = x.fault.raw_code != 0U || !x.fault.known;
    if (m.state.fault_active) {
      m.state.fault_latched = true;
      m.state.motion_state = MotionState::fault;
      for (std::size_t k = 0; k < motors_.size(); ++k) {
        auto & other = motors_[k];
        const bool was_enabled = other.state.enabled;
        other.state.enabled = false;
        other.state.control_mode = ControlMode::disabled;
        other.command.valid = false;
        if (k != i && other.state.motion_state != MotionState::fault) other.state.motion_state = MotionState::disabled;
        if (was_enabled) other.sent_stop_after_inhibit = false;
      }
    } else if (!m.state.enabled && m.state.motion_state != MotionState::fault) {
      m.state.motion_state = MotionState::ready;
    }
    m.have_position_feedback = true;
    m.have_velocity_feedback = true;
    m.last_position_feedback_ns = now;
    m.last_velocity_feedback_ns = now;
    m.state.feedback_valid = true;
  } else if (f.message_type == protocol::MessageType::type3) {
    const auto & x = std::get<protocol::Type3Feedback>(f.payload);
    m.state.velocity_rad_s = static_cast<double>(cfg.direction) * x.velocity_rpm * kTwoPi / 60.0;
    m.state.current_a = x.phase_current_a; m.state.motor_temperature_c = x.motor_temperature_c;
  } else if (f.message_type == protocol::MessageType::type2) {
    const auto & x = std::get<protocol::Type2Feedback>(f.payload);
    m.state.current_a = x.phase_current_a; m.state.motor_temperature_c = x.motor_temperature_c;
  } else if (f.message_type == protocol::MessageType::query) {
    const auto & x = std::get<protocol::QueryResponse>(f.payload);
    m.state.raw_fault = x.fault.raw_code;
    m.state.fault_active = x.fault.raw_code != 0U || !x.fault.known;
    if (m.state.fault_active) {
      m.state.fault_latched = true;
      m.state.motion_state = MotionState::fault;
      for (std::size_t k = 0; k < motors_.size(); ++k) {
        auto & other = motors_[k];
        const bool was_enabled = other.state.enabled;
        other.state.enabled = false;
        other.state.control_mode = ControlMode::disabled;
        other.command.valid = false;
        if (k != i && other.state.motion_state != MotionState::fault) other.state.motion_state = MotionState::disabled;
        if (was_enabled) other.sent_stop_after_inhibit = false;
      }
    } else {
      // Passive pre-arm discovery uses only ENCOS query messages, not a motion command.
      // Query 2 is documented as float RPM. Query 39 is documented as encoder
      // calibration status + raw angle + calibrated angle, with both angles int16/100 deg.
      if (x.query_code == static_cast<std::uint8_t>(protocol::Query::velocity) && x.value_is_float) {
        m.state.velocity_rad_s = static_cast<double>(cfg.direction) *
          static_cast<double>(x.float_value) * kTwoPi / 60.0;
        m.have_velocity_feedback = true;
        m.last_velocity_feedback_ns = now;
      } else if (x.query_code == static_cast<std::uint8_t>(protocol::Query::encoder_angle) && x.raw_length == 7U) {
        const auto raw_u16 = static_cast<std::uint16_t>(
          (static_cast<std::uint16_t>(x.raw[5]) << 8) | x.raw[6]);
        const auto calibrated_raw = static_cast<std::int16_t>(raw_u16);
        const double calibrated_deg = static_cast<double>(calibrated_raw) / 100.0;
        const double motor_pos_rad = calibrated_deg * kPi / 180.0;
        m.state.raw_position_rad = motor_pos_rad;
        m.state.position_rad = static_cast<double>(cfg.direction) * motor_pos_rad + cfg.position_offset_rad;
        m.have_position_feedback = true;
        m.last_position_feedback_ns = now;
      } else if (x.query_code == static_cast<std::uint8_t>(protocol::Query::current) && x.value_is_float) {
        m.state.current_a = x.float_value;
        m.state.estimated_torque_nm = static_cast<double>(cfg.direction) *
          static_cast<double>(x.float_value) * cfg.torque_constant_nm_per_a;
      }
      m.state.feedback_valid = m.have_position_feedback && m.have_velocity_feedback;
      if (m.state.feedback_valid && !m.state.enabled && m.state.motion_state != MotionState::fault) {
        m.state.motion_state = MotionState::ready;
      } else if (!m.state.feedback_valid && m.state.motion_state != MotionState::fault) {
        m.state.motion_state = MotionState::connecting;
      }
    }
  }
}

void DriverCore::refresh_ages(std::uint64_t now)
{
  std::scoped_lock lock(state_mutex_);
  const double fb_timeout = static_cast<double>(config_.feedback_timeout_ms) / 1000.0;
  const double cmd_timeout = static_cast<double>(config_.command_timeout_ms) / 1000.0;
  const double communication_timeout = static_cast<double>(config_.communication_timeout_ms) / 1000.0;
  const bool boot_done = now >= started_ns_ + static_cast<std::uint64_t>(config_.boot_delay_ms) * 1000000ULL;
  bool system_fault_stop = false;
  for (auto & m : motors_) {
    m.state.feedback_age_s =
      m.last_feedback_ns
      ? static_cast<double>(
          now >= m.last_feedback_ns
          ? now - m.last_feedback_ns
          : 0ULL) / 1e9
      : 1e9;
    m.state.command_age_s =
      m.last_command_ns
      ? static_cast<double>(
          now >= m.last_command_ns
          ? now - m.last_command_ns
          : 0ULL) / 1e9
      : 1e9;
    m.state.feedback_fresh = m.state.feedback_valid && m.state.feedback_age_s <= fb_timeout;
    m.state.command_fresh = m.command.valid && m.state.command_age_s <= cmd_timeout;
    m.state.communication_online = m.last_feedback_ns != 0 && m.state.feedback_age_s <= communication_timeout;
    if (!boot_done && m.state.motion_state != MotionState::fault) m.state.motion_state = MotionState::booting;
    else if (boot_done && !m.state.feedback_valid && m.state.motion_state != MotionState::fault) m.state.motion_state = MotionState::connecting;
    if (m.state.enabled && !m.state.feedback_fresh) {
      m.state.timeout_count++;
      m.state.motion_state = MotionState::fault;
      m.state.fault_latched = true;
      system_fault_stop = true;
    }
  }
  if (system_fault_stop) {
    for (auto & m : motors_) {
      const bool was_enabled = m.state.enabled;
      m.state.enabled = false;
      m.state.control_mode = ControlMode::disabled;
      m.command.valid = false;
      if (m.state.motion_state != MotionState::fault) m.state.motion_state = MotionState::disabled;
      if (was_enabled) m.sent_stop_after_inhibit = false;
    }
  }
}

void DriverCore::bus_loop(std::size_t bi) noexcept
{
  auto & bus = *buses_[bi];
  const auto period = std::chrono::nanoseconds(static_cast<long long>(1e9 / config_.control_rate_hz));
  auto next = std::chrono::steady_clock::now();
  while (bus.worker_running.load() && running_.load()) {
    const auto now = monotonic_now_ns();
    process_rx(bus, bi, now);
    refresh_ages(now);

    bool maintenance_active = false;
    {
      std::unique_lock io_lock(bus.io_mutex);
      if (bus.special.active) {
        maintenance_active = true;
        if (!bus.special.sent) {
          const auto request = bus.special.request;
          const auto ji = bus.special.joint_index;
          io_lock.unlock();
          const bool sent = send_frame(bus, ji, request, now);
          io_lock.lock();
          bus.special.sent = sent;
          bus.special.quiet_until_ns = now + static_cast<std::uint64_t>(config_.special_quiet_ms) * 1000000ULL;
          if (!sent) { bus.special.result.message = "failed to transmit special frame"; bus.special.done = true; bus.special.active = false; bus.io_cv.notify_all(); }
        }
        if (bus.special.active && now > bus.special.deadline_ns && !bus.special.ack_received) {
          bus.special.result.message = "special command acknowledgement timeout"; bus.special.done = true; bus.special.active = false; bus.io_cv.notify_all();
        } else if (bus.special.active && bus.special.ack_received && now >= bus.special.quiet_until_ns) {
          bus.special.done = true; bus.special.active = false; bus.io_cv.notify_all();
        }
      }

      if (!bus.special.active && bus.query.active) {
        maintenance_active = true;
        if (!bus.query.sent) {
          const auto ji = bus.query.joint_index;
          const auto q = bus.query.query;
          io_lock.unlock();
          auto enc = protocol::encode_query(config_.joints[ji].actuator_id, q);
          const bool sent = enc && send_frame(bus, ji, enc.frame, now);
          io_lock.lock();
          bus.query.sent = sent;
          if (!sent) { bus.query.result.message = "failed to transmit query"; bus.query.done = true; bus.query.active = false; bus.io_cv.notify_all(); }
        }
        if (bus.query.active && now > bus.query.deadline_ns) {
          bus.query.result.message = "query timeout"; bus.query.done = true; bus.query.active = false; bus.io_cv.notify_all();
        }
      }
    }

    if (!maintenance_active && now >= started_ns_ + static_cast<std::uint64_t>(config_.boot_delay_ms) * 1000000ULL) {
      for (const auto ji : bus.joints) {
        MotorCommand cmd; bool enabled = false; bool send_stop = false; bool send_discovery = false;
        {
          std::scoped_lock lock(state_mutex_);
          auto & m = motors_[ji];
          enabled = m.state.enabled;
          cmd = m.command;
          const auto command_timeout_ns =
            static_cast<std::uint64_t>(
              config_.command_timeout_ms) * 1000000ULL;

          const auto feedback_timeout_ns =
            static_cast<std::uint64_t>(
              config_.feedback_timeout_ms) * 1000000ULL;

          // A command/feedback timestamp may be updated by another
          // thread after this bus cycle captured 'now'.  In that case
          // timestamp > now means NEWER data, not stale data.  Never
          // subtract unsigned timestamps until their ordering is known.
          const bool fresh =
            m.last_command_ns != 0U &&
            (
              m.last_command_ns >= now ||
              now - m.last_command_ns <= command_timeout_ns
            );

          const bool fb_fresh =
            m.last_feedback_ns != 0U &&
            (
              m.last_feedback_ns >= now ||
              now - m.last_feedback_ns <= feedback_timeout_ns
            );
          if (enabled && (!safety_permit_.load() || !power_permit_.load())) {
            enabled = false;
          } else if (enabled && (!fresh || !fb_fresh || m.state.fault_active)) {
            m.state.motion_state = MotionState::fault;
            m.state.fault_latched = true;
            enabled = false;
          }
          if (!enabled && m.state.enabled) {
            // Drop the entire robot out of the enabled state. Actual zero-current stop frames
            // are emitted by each bus worker on the following branch/cycle.
          }
          if (!enabled && !m.sent_stop_after_inhibit) { send_stop = true; m.sent_stop_after_inhibit = true; }
          const bool need_feedback = !m.state.feedback_fresh;
          if (!enabled && !send_stop && need_feedback &&
              (m.last_discovery_tx_ns == 0 || now - m.last_discovery_tx_ns >= static_cast<std::uint64_t>(config_.discovery_period_ms) * 1000000ULL)) {
            send_discovery = true;
            m.last_discovery_tx_ns = now;
          }
        }
        if (!enabled) {
          bool was_enabled = false;
          { std::scoped_lock lock(state_mutex_); was_enabled = motors_[ji].state.enabled; }
          if (was_enabled) disable_all();
        }
        if (enabled && cmd.valid) {
          const auto enc = encode_command(ji, cmd);
          if (enc) {
            if (!send_frame(bus, ji, enc.frame, now)) {
              { std::scoped_lock lock(state_mutex_); motors_[ji].state.fault_latched = true; motors_[ji].state.motion_state = MotionState::fault; }
              disable_all();
            }
          } else {
            { std::scoped_lock lock(state_mutex_); motors_[ji].state.invalid_frame_count++; motors_[ji].state.fault_latched = true; motors_[ji].state.motion_state = MotionState::fault; }
            disable_all();
          }
        } else if (send_stop) {
          const auto enc = protocol::encode_current(config_.joints[ji].actuator_id, 0.0F, protocol::AckType::type1);
          if (enc) send_frame(bus, ji, enc.frame, now);
        } else if (send_discovery) {
          protocol::Query discovery_query = protocol::Query::encoder_angle;
          {
            std::scoped_lock lock(state_mutex_);
            auto & m = motors_[ji];
            discovery_query = (m.discovery_phase++ % 2U == 0U) ?
              protocol::Query::encoder_angle : protocol::Query::velocity;
          }
          const auto enc = protocol::encode_query(config_.joints[ji].actuator_id, discovery_query);
          if (enc) send_frame(bus, ji, enc.frame, now);
        }
      }
    }

    next += period;
    std::this_thread::sleep_until(next);
    if (std::chrono::steady_clock::now() > next + 10 * period) next = std::chrono::steady_clock::now();
  }
}

bool DriverCore::wait_for_query(BusRuntime & bus, std::chrono::milliseconds timeout, QueryValue & result)
{
  std::unique_lock lock(bus.io_mutex);
  const bool ok = bus.io_cv.wait_for(lock, timeout, [&] { return bus.query.done || !bus.query.active; });
  result = bus.query.result;
  if (!ok) { bus.query.active = false; bus.query.done = true; result.success = false; if (result.message.empty()) result.message = "query wait timeout"; }
  return result.success;
}

bool DriverCore::wait_for_special(BusRuntime & bus, std::chrono::milliseconds timeout, SpecialResult & result)
{
  std::unique_lock lock(bus.io_mutex);
  const bool ok = bus.io_cv.wait_for(lock, timeout, [&] { return bus.special.done || (!bus.special.active && bus.special.sent); });
  result = bus.special.result;
  if (!ok) { bus.special.active = false; bus.special.done = true; result.success = false; if (result.message.empty()) result.message = "special transaction wait timeout"; }
  return result.success;
}

}  // namespace encos_driver
