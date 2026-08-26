#include "encos_driver/encos_driver_node.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>
#include <set>
#include <sstream>
#include <stdexcept>
#include <unordered_map>

#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "encos_driver/robot1_impedance_adapter.hpp"

namespace encos_driver
{
namespace
{
const std::vector<std::string> kRobot1JointNames = {
  "left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee_pitch", "left_ankle_pitch", "left_ankle_roll",
  "right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee_pitch", "right_ankle_pitch", "right_ankle_roll",
  "left_shoulder_pitch", "left_shoulder_roll", "left_shoulder_yaw", "left_elbow_pitch",
  "right_shoulder_pitch", "right_shoulder_roll", "right_shoulder_yaw", "right_elbow_pitch",
  "head_yaw", "head_pitch", "waist_yaw"};

const std::vector<std::string> kRobot1Groups = {
  "left_leg", "left_leg", "left_leg", "left_leg", "left_leg", "left_leg",
  "right_leg", "right_leg", "right_leg", "right_leg", "right_leg", "right_leg",
  "left_arm", "left_arm", "left_arm", "left_arm",
  "right_arm", "right_arm", "right_arm", "right_arm",
  "head", "head", "waist"};

const std::vector<std::int64_t> kRobot1Ids = {
  1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23};

std::vector<std::int64_t> all_zero_bus_indices()
{
  return std::vector<std::int64_t>(23, 0);
}

// The original Layer 02 ENCOS map uses short hardware joint names, while the
// existing MuJoCo/ros2_control stack may use canonical *_joint names. Commands
// are resolved by name, never array index, and this bridge accepts either form.
std::string alternate_robot1_joint_name(const std::string & name)
{
  static const std::unordered_map<std::string, std::string> aliases = {
    {"left_hip_yaw", "left_hip_yaw_joint"}, {"left_hip_yaw_joint", "left_hip_yaw"},
    {"left_hip_roll", "left_hip_roll_joint"}, {"left_hip_roll_joint", "left_hip_roll"},
    {"left_hip_pitch", "left_hip_pitch_joint"}, {"left_hip_pitch_joint", "left_hip_pitch"},
    {"left_knee_pitch", "left_knee_joint"}, {"left_knee_joint", "left_knee_pitch"},
    {"left_ankle_pitch", "left_ankle_pitch_joint"}, {"left_ankle_pitch_joint", "left_ankle_pitch"},
    {"left_ankle_roll", "left_ankle_roll_joint"}, {"left_ankle_roll_joint", "left_ankle_roll"},
    {"right_hip_yaw", "right_hip_yaw_joint"}, {"right_hip_yaw_joint", "right_hip_yaw"},
    {"right_hip_roll", "right_hip_roll_joint"}, {"right_hip_roll_joint", "right_hip_roll"},
    {"right_hip_pitch", "right_hip_pitch_joint"}, {"right_hip_pitch_joint", "right_hip_pitch"},
    {"right_knee_pitch", "right_knee_joint"}, {"right_knee_joint", "right_knee_pitch"},
    {"right_ankle_pitch", "right_ankle_pitch_joint"}, {"right_ankle_pitch_joint", "right_ankle_pitch"},
    {"right_ankle_roll", "right_ankle_roll_joint"}, {"right_ankle_roll_joint", "right_ankle_roll"},
    {"left_shoulder_pitch", "left_shoulder_pitch_joint"}, {"left_shoulder_pitch_joint", "left_shoulder_pitch"},
    {"left_shoulder_roll", "left_shoulder_roll_joint"}, {"left_shoulder_roll_joint", "left_shoulder_roll"},
    {"left_shoulder_yaw", "left_shoulder_yaw_joint"}, {"left_shoulder_yaw_joint", "left_shoulder_yaw"},
    {"left_elbow_pitch", "left_elbow_joint"}, {"left_elbow_joint", "left_elbow_pitch"},
    {"right_shoulder_pitch", "right_shoulder_pitch_joint"}, {"right_shoulder_pitch_joint", "right_shoulder_pitch"},
    {"right_shoulder_roll", "right_shoulder_roll_joint"}, {"right_shoulder_roll_joint", "right_shoulder_roll"},
    {"right_shoulder_yaw", "right_shoulder_yaw_joint"}, {"right_shoulder_yaw_joint", "right_shoulder_yaw"},
    {"right_elbow_pitch", "right_elbow_joint"}, {"right_elbow_joint", "right_elbow_pitch"},
    {"head_yaw", "neck_yaw_joint"}, {"neck_yaw_joint", "head_yaw"},
    {"head_pitch", "neck_pitch_joint"}, {"neck_pitch_joint", "head_pitch"},
    {"waist_yaw", "waist_yaw_joint"}, {"waist_yaw_joint", "waist_yaw"},
  };
  const auto it = aliases.find(name);
  return it == aliases.end() ? std::string{} : it->second;
}

std::string fault_description(std::uint8_t raw)
{
  return protocol::fault_string(raw);
}

void add_kv(diagnostic_msgs::msg::DiagnosticStatus & s, const std::string & key, const std::string & value)
{
  diagnostic_msgs::msg::KeyValue kv;
  kv.key = key;
  kv.value = value;
  s.values.push_back(std::move(kv));
}

template<typename T>
void require_size(const T & container, std::size_t n, const char * label)
{
  if (container.size() != n) {
    throw std::runtime_error(std::string(label) + " must have " + std::to_string(n) + " entries");
  }
}

}  // namespace

EncosDriverNode::EncosDriverNode(const rclcpp::NodeOptions & options)
: rclcpp_lifecycle::LifecycleNode("encos_driver_node", options)
{
  // Robot1 production topics.
  declare_parameter<std::string>("safe_command_topic", "/humanoid/control/joint_impedance_safe");
  declare_parameter<std::string>("joint_state_topic", "/joint/state");

  // One USB-CAN adapter is the default profile requested for initial Robot1 development.
  // Keep ENCOS physical CAN at 1 Mbit/s; reduce only application frame rate.
  declare_parameter<std::vector<std::string>>("buses", {"can0"});
  declare_parameter<std::vector<std::string>>("joint_names", kRobot1JointNames);
  declare_parameter<std::vector<std::string>>("group_names", kRobot1Groups);
  declare_parameter<std::vector<std::string>>("actuator_models", std::vector<std::string>(23, "UNVERIFIED"));
  declare_parameter<std::vector<std::int64_t>>("actuator_ids", kRobot1Ids);
  declare_parameter<std::vector<std::int64_t>>("bus_indices", all_zero_bus_indices());
  declare_parameter<std::vector<std::int64_t>>("direction", std::vector<std::int64_t>(23, 1));
  declare_parameter<std::vector<double>>("position_offset_rad", std::vector<double>(23, 0.0));

  // These are intentionally conservative placeholders. Motion is blocked until limits_verified=true.
  declare_parameter<std::vector<double>>("position_min_rad", std::vector<double>(23, -1.0));
  declare_parameter<std::vector<double>>("position_max_rad", std::vector<double>(23, 1.0));
  declare_parameter<std::vector<double>>("velocity_max_rad_s", std::vector<double>(23, 1.0));
  declare_parameter<std::vector<double>>("current_max_a", std::vector<double>(23, 2.0));
  declare_parameter<std::vector<double>>("torque_max_nm", std::vector<double>(23, 3.0));
  declare_parameter<std::vector<double>>("torque_constant_nm_per_a", std::vector<double>(23, 1.0));

  // V1.19 explicitly says hybrid ranges are motor-model dependent. The defaults are only
  // protocol placeholders and remain unusable for motion while limits_verified=false.
  declare_parameter<std::vector<double>>("hybrid_kp_min", std::vector<double>(23, 0.0));
  declare_parameter<std::vector<double>>("hybrid_kp_max", std::vector<double>(23, 500.0));
  declare_parameter<std::vector<double>>("hybrid_kd_min", std::vector<double>(23, 0.0));
  declare_parameter<std::vector<double>>("hybrid_kd_max", std::vector<double>(23, 5.0));
  declare_parameter<std::vector<double>>("hybrid_position_min_rad", std::vector<double>(23, -12.5));
  declare_parameter<std::vector<double>>("hybrid_position_max_rad", std::vector<double>(23, 12.5));
  declare_parameter<std::vector<double>>("hybrid_velocity_min_rad_s", std::vector<double>(23, -18.0));
  declare_parameter<std::vector<double>>("hybrid_velocity_max_rad_s", std::vector<double>(23, 18.0));
  declare_parameter<std::vector<double>>("hybrid_torque_min_nm", std::vector<double>(23, -30.0));
  declare_parameter<std::vector<double>>("hybrid_torque_max_nm", std::vector<double>(23, 30.0));
  declare_parameter<std::vector<double>>("hybrid_current_min_a", std::vector<double>(23, -30.0));
  declare_parameter<std::vector<double>>("hybrid_current_max_a", std::vector<double>(23, 30.0));

  declare_parameter<double>("control_rate_hz", 50.0);
  declare_parameter<double>("state_publish_rate_hz", 25.0);
  declare_parameter<int>("boot_delay_ms", 5000);
  declare_parameter<int>("safe_command_timeout_ms", 200);
  declare_parameter<int>("motor_command_timeout_ms", 350);
  declare_parameter<int>("feedback_timeout_ms", 150);
  declare_parameter<int>("communication_timeout_ms", 500);
  declare_parameter<int>("discovery_period_ms", 250);
  declare_parameter<int>("discovery_state_timeout_ms", 1500);
  declare_parameter<int>("tx_inter_frame_gap_us", 250);
  declare_parameter<int>("special_timeout_ms", 1200);
  declare_parameter<int>("special_quiet_ms", 600);

  declare_parameter<bool>("limits_verified", false);
  declare_parameter<bool>("torque_constants_verified", false);
  declare_parameter<bool>("maintenance_enabled", false);
  declare_parameter<bool>("require_all_23_joints", true);
  declare_parameter<bool>("system_stop_on_any_disabled_joint", false);
}

DriverConfig EncosDriverNode::load_config()
{
  DriverConfig c;
  const auto bus_names = get_parameter("buses").as_string_array();
  for (const auto & name : bus_names) {
    c.buses.push_back(BusConfig{name, 1000000});
  }

  const auto names = get_parameter("joint_names").as_string_array();
  const auto groups = get_parameter("group_names").as_string_array();
  const auto models = get_parameter("actuator_models").as_string_array();
  const auto ids = get_parameter("actuator_ids").as_integer_array();
  const auto bus_indices = get_parameter("bus_indices").as_integer_array();
  const auto direction = get_parameter("direction").as_integer_array();
  const auto offsets = get_parameter("position_offset_rad").as_double_array();
  const auto pmin = get_parameter("position_min_rad").as_double_array();
  const auto pmax = get_parameter("position_max_rad").as_double_array();
  const auto vmax = get_parameter("velocity_max_rad_s").as_double_array();
  const auto imax = get_parameter("current_max_a").as_double_array();
  const auto tmax = get_parameter("torque_max_nm").as_double_array();
  const auto kt = get_parameter("torque_constant_nm_per_a").as_double_array();
  const auto hkpmin = get_parameter("hybrid_kp_min").as_double_array();
  const auto hkpmax = get_parameter("hybrid_kp_max").as_double_array();
  const auto hkdmin = get_parameter("hybrid_kd_min").as_double_array();
  const auto hkdmax = get_parameter("hybrid_kd_max").as_double_array();
  const auto hpmin = get_parameter("hybrid_position_min_rad").as_double_array();
  const auto hpmax = get_parameter("hybrid_position_max_rad").as_double_array();
  const auto hvmin = get_parameter("hybrid_velocity_min_rad_s").as_double_array();
  const auto hvmax = get_parameter("hybrid_velocity_max_rad_s").as_double_array();
  const auto htmin = get_parameter("hybrid_torque_min_nm").as_double_array();
  const auto htmax = get_parameter("hybrid_torque_max_nm").as_double_array();
  const auto hcmin = get_parameter("hybrid_current_min_a").as_double_array();
  const auto hcmax = get_parameter("hybrid_current_max_a").as_double_array();

  const std::size_t n = names.size();
  require_size(groups, n, "group_names");
  require_size(models, n, "actuator_models");
  require_size(ids, n, "actuator_ids");
  require_size(bus_indices, n, "bus_indices");
  require_size(direction, n, "direction");
  require_size(offsets, n, "position_offset_rad");
  require_size(pmin, n, "position_min_rad");
  require_size(pmax, n, "position_max_rad");
  require_size(vmax, n, "velocity_max_rad_s");
  require_size(imax, n, "current_max_a");
  require_size(tmax, n, "torque_max_nm");
  require_size(kt, n, "torque_constant_nm_per_a");
  require_size(hkpmin, n, "hybrid_kp_min");
  require_size(hkpmax, n, "hybrid_kp_max");
  require_size(hkdmin, n, "hybrid_kd_min");
  require_size(hkdmax, n, "hybrid_kd_max");
  require_size(hpmin, n, "hybrid_position_min_rad");
  require_size(hpmax, n, "hybrid_position_max_rad");
  require_size(hvmin, n, "hybrid_velocity_min_rad_s");
  require_size(hvmax, n, "hybrid_velocity_max_rad_s");
  require_size(htmin, n, "hybrid_torque_min_nm");
  require_size(htmax, n, "hybrid_torque_max_nm");
  require_size(hcmin, n, "hybrid_current_min_a");
  require_size(hcmax, n, "hybrid_current_max_a");

  if (require_all_23_joints_ && n != 23U) {
    throw std::runtime_error("Robot1 production profile requires exactly 23 actuated joints");
  }

  c.joints.reserve(n);
  for (std::size_t i = 0; i < n; ++i) {
    if (ids[i] <= 0 || ids[i] >= static_cast<std::int64_t>(protocol::kSpecialCanId)) {
      throw std::runtime_error("invalid ENCOS CAN ID for " + names[i]);
    }
    if (bus_indices[i] < 0 || static_cast<std::size_t>(bus_indices[i]) >= c.buses.size()) {
      throw std::runtime_error("invalid bus index for " + names[i]);
    }
    JointConfig j;
    j.name = names[i];
    j.group_name = groups[i];
    j.actuator_model = models[i];
    j.actuator_id = static_cast<std::uint16_t>(ids[i]);
    j.bus_index = static_cast<std::size_t>(bus_indices[i]);
    j.direction = static_cast<int>(direction[i]);
    j.position_offset_rad = offsets[i];
    j.position_min_rad = pmin[i];
    j.position_max_rad = pmax[i];
    j.velocity_max_rad_s = vmax[i];
    j.current_max_a = imax[i];
    j.torque_max_nm = tmax[i];
    j.torque_constant_nm_per_a = kt[i];
    j.hybrid_ranges.kp_min = static_cast<float>(hkpmin[i]);
    j.hybrid_ranges.kp_max = static_cast<float>(hkpmax[i]);
    j.hybrid_ranges.kd_min = static_cast<float>(hkdmin[i]);
    j.hybrid_ranges.kd_max = static_cast<float>(hkdmax[i]);
    j.hybrid_ranges.position_min_rad = static_cast<float>(hpmin[i]);
    j.hybrid_ranges.position_max_rad = static_cast<float>(hpmax[i]);
    j.hybrid_ranges.velocity_min_rad_s = static_cast<float>(hvmin[i]);
    j.hybrid_ranges.velocity_max_rad_s = static_cast<float>(hvmax[i]);
    j.hybrid_ranges.torque_min_nm = static_cast<float>(htmin[i]);
    j.hybrid_ranges.torque_max_nm = static_cast<float>(htmax[i]);
    j.hybrid_ranges.current_min_a = static_cast<float>(hcmin[i]);
    j.hybrid_ranges.current_max_a = static_cast<float>(hcmax[i]);
    c.joints.push_back(std::move(j));
  }

  c.control_rate_hz = get_parameter("control_rate_hz").as_double();
  c.boot_delay_ms = static_cast<std::uint32_t>(get_parameter("boot_delay_ms").as_int());
  c.command_timeout_ms = static_cast<std::uint32_t>(get_parameter("motor_command_timeout_ms").as_int());
  c.feedback_timeout_ms = static_cast<std::uint32_t>(get_parameter("feedback_timeout_ms").as_int());
  c.communication_timeout_ms = static_cast<std::uint32_t>(get_parameter("communication_timeout_ms").as_int());
  c.discovery_period_ms = static_cast<std::uint32_t>(get_parameter("discovery_period_ms").as_int());
  c.discovery_state_timeout_ms = static_cast<std::uint32_t>(get_parameter("discovery_state_timeout_ms").as_int());
  c.tx_inter_frame_gap_us = static_cast<std::uint32_t>(get_parameter("tx_inter_frame_gap_us").as_int());
  c.special_timeout_ms = static_cast<std::uint32_t>(get_parameter("special_timeout_ms").as_int());
  c.special_quiet_ms = static_cast<std::uint32_t>(get_parameter("special_quiet_ms").as_int());
  c.maintenance_enabled = maintenance_enabled_;
  c.allow_zero_current_feedback_probe = false;  // production node uses passive ENCOS queries instead
  return c;
}

EncosDriverNode::CallbackReturn EncosDriverNode::on_configure(const rclcpp_lifecycle::State &)
{
  std::scoped_lock lock(lifecycle_mutex_);
  try {
    safe_command_topic_ = get_parameter("safe_command_topic").as_string();
    joint_state_topic_ = get_parameter("joint_state_topic").as_string();
    limits_verified_ = get_parameter("limits_verified").as_bool();
    torque_constants_verified_ = get_parameter("torque_constants_verified").as_bool();
    maintenance_enabled_ = get_parameter("maintenance_enabled").as_bool();
    require_all_23_joints_ = get_parameter("require_all_23_joints").as_bool();
    system_stop_on_any_disabled_joint_ = get_parameter("system_stop_on_any_disabled_joint").as_bool();
    safe_command_timeout_ms_ = static_cast<std::uint32_t>(get_parameter("safe_command_timeout_ms").as_int());
    state_publish_rate_hz_ = get_parameter("state_publish_rate_hz").as_double();
    if (!(state_publish_rate_hz_ > 0.0) || safe_command_timeout_ms_ < 50U) {
      throw std::runtime_error("invalid state_publish_rate_hz or safe_command_timeout_ms");
    }
    auto config = load_config();
    core_ = std::make_unique<DriverCore>(std::move(config));
    std::string error;
    if (!core_->validate(error)) throw std::runtime_error(error);
    previous_fault_latched_.assign(core_->config().joints.size(), false);
    previous_enabled_.assign(core_->config().joints.size(), false);
    create_ros_interfaces();

    RCLCPP_INFO(get_logger(),
      "configured ENCOS V1.19 Robot1 driver: %zu joints, %zu CAN bus(es), input=%s output=%s",
      core_->config().joints.size(), core_->config().buses.size(),
      safe_command_topic_.c_str(), joint_state_topic_.c_str());
    if (!limits_verified_) {
      RCLCPP_WARN(get_logger(), "limits_verified=false: motion commands will be rejected until Robot1 limits/model ranges are verified");
    }
    return CallbackReturn::SUCCESS;
  } catch (const std::exception & e) {
    RCLCPP_ERROR(get_logger(), "configure failed: %s", e.what());
    destroy_ros_interfaces();
    core_.reset();
    return CallbackReturn::FAILURE;
  }
}

EncosDriverNode::CallbackReturn EncosDriverNode::on_activate(const rclcpp_lifecycle::State &)
{
  std::scoped_lock lock(lifecycle_mutex_);
  if (!core_) return CallbackReturn::FAILURE;
  std::string error;
  if (!core_->start(error)) {
    RCLCPP_ERROR(get_logger(), "failed to start CAN core: %s", error.c_str());
    return CallbackReturn::FAILURE;
  }
  core_->set_safety_permit(false, false);
  core_->set_power_permit(true);
  last_valid_safe_command_ns_ = 0;
  joint_pub_->on_activate();
  actuator_pub_->on_activate();
  driver_pub_->on_activate();
  bus_pub_->on_activate();
  fault_pub_->on_activate();
  diagnostics_pub_->on_activate();
  active_.store(true);
  RCLCPP_INFO(get_logger(), "ENCOS driver active; passive query discovery begins after the 5 s boot guard; no motion until a valid safe impedance command arrives");
  return CallbackReturn::SUCCESS;
}

EncosDriverNode::CallbackReturn EncosDriverNode::on_deactivate(const rclcpp_lifecycle::State &)
{
  std::scoped_lock lock(lifecycle_mutex_);
  active_.store(false);
  if (core_) {
    core_->set_safety_permit(false, false);
    core_->disable_all();
    core_->stop();
  }
  if (joint_pub_) joint_pub_->on_deactivate();
  if (actuator_pub_) actuator_pub_->on_deactivate();
  if (driver_pub_) driver_pub_->on_deactivate();
  if (bus_pub_) bus_pub_->on_deactivate();
  if (fault_pub_) fault_pub_->on_deactivate();
  if (diagnostics_pub_) diagnostics_pub_->on_deactivate();
  return CallbackReturn::SUCCESS;
}

EncosDriverNode::CallbackReturn EncosDriverNode::on_cleanup(const rclcpp_lifecycle::State &)
{
  std::scoped_lock lock(lifecycle_mutex_);
  active_.store(false);
  if (core_) core_->stop();
  destroy_ros_interfaces();
  core_.reset();
  return CallbackReturn::SUCCESS;
}

EncosDriverNode::CallbackReturn EncosDriverNode::on_shutdown(const rclcpp_lifecycle::State &)
{
  active_.store(false);
  if (core_) {
    core_->set_safety_permit(false, false);
    core_->disable_all();
    core_->stop();
  }
  return CallbackReturn::SUCCESS;
}

EncosDriverNode::CallbackReturn EncosDriverNode::on_error(const rclcpp_lifecycle::State &)
{
  active_.store(false);
  if (core_) {
    core_->set_safety_permit(false, false);
    core_->disable_all();
    core_->stop();
  }
  return CallbackReturn::SUCCESS;
}

void EncosDriverNode::create_ros_interfaces()
{
  const auto command_qos = rclcpp::QoS(rclcpp::KeepLast(1)).reliable().durability_volatile();
  const auto state_qos = rclcpp::QoS(rclcpp::KeepLast(10)).reliable().durability_volatile();
  safe_impedance_sub_ = create_subscription<humanoid_control_msgs::msg::JointImpedanceCommand>(
    safe_command_topic_, command_qos,
    std::bind(&EncosDriverNode::safe_impedance_cb, this, std::placeholders::_1));
  joint_pub_ = create_publisher<sensor_msgs::msg::JointState>(joint_state_topic_, state_qos);
  actuator_pub_ = create_publisher<encos_interfaces::msg::ActuatorStateArray>("/encos/actuator_states", state_qos);
  driver_pub_ = create_publisher<encos_interfaces::msg::DriverState>("/encos/driver_state", state_qos);
  bus_pub_ = create_publisher<encos_interfaces::msg::CanBusStateArray>("/encos/can_bus_states", state_qos);
  fault_pub_ = create_publisher<encos_interfaces::msg::FaultEvent>("/encos/fault_events", state_qos);
  diagnostics_pub_ = create_publisher<diagnostic_msgs::msg::DiagnosticArray>("/diagnostics", state_qos);
  watchdog_timer_ = create_wall_timer(std::chrono::milliseconds(20), std::bind(&EncosDriverNode::watchdog_tick, this));
  const auto publish_period = std::chrono::duration<double>(1.0 / state_publish_rate_hz_);
  publish_timer_ = create_wall_timer(
    std::chrono::duration_cast<std::chrono::nanoseconds>(publish_period),
    std::bind(&EncosDriverNode::publish_state, this));
  query_srv_ = create_service<encos_interfaces::srv::QueryActuator>(
    "/encos/query_actuator",
    [this](const std::shared_ptr<encos_interfaces::srv::QueryActuator::Request> req,
           std::shared_ptr<encos_interfaces::srv::QueryActuator::Response> res) {
      if (!core_ || !active_.load()) { res->success = false; res->message = "driver not active"; return; }
      const auto ji = core_->joint_index(req->joint_name);
      if (!ji) { res->success = false; res->message = "unknown joint"; return; }
      const bool supported_query =
        (req->query_code >= 1U && req->query_code <= 5U) ||
        (req->query_code >= 22U && req->query_code <= 39U);
      if (!supported_query) { res->success = false; res->message = "unsupported ENCOS V1.19 query code"; return; }
      const auto q = static_cast<protocol::Query>(req->query_code);
      const auto result = core_->query(*ji, q, std::chrono::milliseconds(600));
      res->success = result.success;
      res->value = result.value;
      res->raw_encos_fault = result.raw_fault;
      res->result_code = result.success ? 0U : 1U;
      res->scalar_valid = result.success &&
        ((req->query_code >= 1U && req->query_code <= 5U) || req->query_code == 22U || req->query_code == 31U);
      res->raw_data.assign(result.raw.begin(), result.raw.begin() + result.raw_length);
      if (req->query_code == 2U) res->unit = "rpm";
      else if (req->query_code == 3U) res->unit = "A";
      else if (req->query_code == 4U) res->unit = "W";
      else if (req->query_code == 5U) res->unit = "protocol_raw";
      else if (req->query_code == 22U) res->unit = "Kt_x100_raw";
      else if (req->query_code == 31U) res->unit = "ms";
      else if (req->query_code == 1U) res->unit = "ENCOS angle-system (manual does not explicitly state the unit here)";
      else res->unit = "multi_value_protocol_raw";
      res->message = result.message;
    });
  recover_srv_ = create_service<encos_interfaces::srv::RecoverFaults>(
    "/encos/recover_faults",
    [this](const std::shared_ptr<encos_interfaces::srv::RecoverFaults::Request> req,
           std::shared_ptr<encos_interfaces::srv::RecoverFaults::Response> res) {
      if (!core_ || !active_.load()) { res->accepted = false; res->message = "driver not active"; return; }
      if (!req->operator_confirmed) { res->accepted = false; res->message = "operator_confirmed is required"; return; }
      if (!all_motors_disabled()) { res->accepted = false; res->message = "disable all motors before clearing fault latches"; return; }
      std::string error;
      auto indices = select_joints(req->group_name, req->joint_names, error);
      if (!error.empty()) { res->accepted = false; res->message = error; return; }
      core_->clear_fault_latches(indices);
      const auto states = core_->motor_states();
      for (const auto i : indices) {
        if (i < states.size() && states[i].fault_latched) res->remaining_faulted_joints.push_back(states[i].joint_name);
        else if (i < states.size()) res->recovered_joints.push_back(states[i].joint_name);
      }
      res->accepted = res->remaining_faulted_joints.empty();
      res->result_code = res->accepted ? 0U : 2U;
      res->message = res->accepted ? "fault latches cleared where the physical fault condition is absent" : "one or more physical fault conditions remain";
    });
  can_id_srv_ = create_service<encos_interfaces::srv::SetCanId>(
    "/encos/set_can_id",
    [this](const std::shared_ptr<encos_interfaces::srv::SetCanId::Request> req,
           std::shared_ptr<encos_interfaces::srv::SetCanId::Response> res) {
      if (!maintenance_enabled_) { res->success = false; res->message = "maintenance_enabled=false"; return; }
      if (!req->operator_confirmed) { res->success = false; res->message = "operator_confirmed is required"; return; }
      if (!core_ || !active_.load() || !all_motors_disabled()) { res->success = false; res->message = "driver must be active with all motors disabled"; return; }
      const auto ji = find_joint_by_address(req->can_interface, req->old_id);
      if (!ji) { res->success = false; res->message = "configured old ID/interface not found"; return; }
      const auto result = core_->set_can_id(*ji, req->new_id, std::chrono::milliseconds(1200));
      res->success = result.success;
      res->result_code = result.success ? 0U : 1U;
      res->confirmed_id = result.success ? req->new_id : req->old_id;
      res->message = result.message;
    });
  communication_mode_srv_ = create_service<encos_interfaces::srv::SetCommunicationMode>(
    "/encos/set_communication_mode",
    [this](const std::shared_ptr<encos_interfaces::srv::SetCommunicationMode::Request> req,
           std::shared_ptr<encos_interfaces::srv::SetCommunicationMode::Response> res) {
      if (!maintenance_enabled_) { res->success = false; res->message = "maintenance_enabled=false"; return; }
      if (!req->operator_confirmed) { res->success = false; res->message = "operator_confirmed is required"; return; }
      if (!core_ || !active_.load() || !all_motors_disabled()) { res->success = false; res->message = "driver must be active with all motors disabled"; return; }
      const auto ji = core_->joint_index(req->joint_name);
      if (!ji) { res->success = false; res->message = "unknown joint"; return; }
      if (req->communication_mode > 2U) { res->success = false; res->message = "invalid communication mode"; return; }
      const auto mode = static_cast<protocol::CommunicationMode>(req->communication_mode);
      const auto result = core_->set_communication_mode(*ji, mode, std::chrono::milliseconds(1200));
      res->success = result.success;
      res->result_code = result.success ? 0U : 1U;
      res->confirmed_mode = req->communication_mode;
      res->message = result.message;
    });
  set_zero_srv_ = create_service<encos_interfaces::srv::SetZero>(
    "/encos/set_zero",
    [this](const std::shared_ptr<encos_interfaces::srv::SetZero::Request> req,
           std::shared_ptr<encos_interfaces::srv::SetZero::Response> res) {
      if (!maintenance_enabled_) { res->success = false; res->message = "maintenance_enabled=false"; return; }
      if (!req->operator_confirmed) { res->success = false; res->message = "operator_confirmed is required"; return; }
      if (!core_ || !active_.load() || !all_motors_disabled()) { res->success = false; res->message = "driver must be active with all motors disabled"; return; }
      const auto ji = core_->joint_index(req->joint_name);
      if (!ji) { res->success = false; res->message = "unknown joint"; return; }
      if (req->use_offset && (!std::isfinite(req->offset_deg) || req->offset_deg < -327.68 || req->offset_deg > 327.67)) {
        res->success = false; res->message = "offset_deg must fit ENCOS int16 x100 range"; return;
      }
      std::optional<float> offset;
      if (req->use_offset) offset = static_cast<float>(req->offset_deg);
      const auto result = core_->set_zero(*ji, offset, std::chrono::milliseconds(1200));
      res->success = result.success;
      res->result_code = result.success ? 0U : 1U;
      res->message = result.message;
    });
}

void EncosDriverNode::destroy_ros_interfaces()
{
  watchdog_timer_.reset();
  publish_timer_.reset();
  safe_impedance_sub_.reset();
  query_srv_.reset();
  recover_srv_.reset();
  can_id_srv_.reset();
  communication_mode_srv_.reset();
  set_zero_srv_.reset();
  joint_pub_.reset();
  actuator_pub_.reset();
  driver_pub_.reset();
  bus_pub_.reset();
  fault_pub_.reset();
  diagnostics_pub_.reset();
}

void EncosDriverNode::safe_impedance_cb(
  const humanoid_control_msgs::msg::JointImpedanceCommand::SharedPtr msg)
{
  if (!active_.load() || !core_) return;
  std::scoped_lock callback_lock(command_mutex_);

  try {
    const auto & names = robot1_adapter::joint_names(*msg);
    const auto & q_des = robot1_adapter::desired_position(*msg);
    const auto & dq_des = robot1_adapter::desired_velocity(*msg);
    const auto & kp = robot1_adapter::kp(*msg);
    const auto & kd = robot1_adapter::kd(*msg);
    const auto & tau_ff = robot1_adapter::feedforward_torque(*msg);
    const auto & enabled = robot1_adapter::enabled(*msg);

    const std::size_t n = names.size();
    if (n == 0U) { reject_command("empty JointImpedanceCommand"); return; }
    if (q_des.size() != n || dq_des.size() != n || kp.size() != n || kd.size() != n ||
        tau_ff.size() != n || enabled.size() != n) {
      reject_command("JointImpedanceCommand arrays have inconsistent lengths");
      return;
    }
    if (require_all_23_joints_ && n != core_->config().joints.size()) {
      reject_command("safe command must contain exactly all 23 Robot1 actuated joints");
      return;
    }

    std::vector<std::optional<std::size_t>> mapping(n);
    std::set<std::size_t> unique_indices;
    for (std::size_t k = 0; k < n; ++k) {
      auto ji = core_->joint_index(names[k]);
      if (!ji) {
        const auto alternate = alternate_robot1_joint_name(names[k]);
        if (!alternate.empty()) ji = core_->joint_index(alternate);
      }
      if (!ji) { reject_command("unknown joint in safe command: " + names[k]); return; }
      if (!unique_indices.insert(*ji).second) { reject_command("duplicate/aliased joint in safe command: " + names[k]); return; }
      mapping[k] = ji;
    }
    if (require_all_23_joints_ && unique_indices.size() != core_->config().joints.size()) {
      reject_command("safe command does not contain the complete configured 23-joint set");
      return;
    }

    bool any_enabled = false;
    bool any_disabled = false;
    const auto stamp_ns = monotonic_now_ns();
    std::vector<MotorCommand> commands(n);

    for (std::size_t k = 0; k < n; ++k) {
      const bool en = static_cast<bool>(enabled[k]);
      any_enabled = any_enabled || en;
      any_disabled = any_disabled || !en;
      if (!en) continue;

      MotorCommand c;
      c.mode = ControlMode::hybrid;
      c.position_rad = static_cast<double>(q_des[k]);
      c.velocity_rad_s = static_cast<double>(dq_des[k]);
      c.kp = static_cast<double>(kp[k]);
      c.kd = static_cast<double>(kd[k]);
      c.effort = static_cast<double>(tau_ff[k]);
      c.velocity_limit_rad_s = 0.0;
      c.current_limit_a = 0.0;
      c.sequence = accepted_command_count_ + 1U;
      c.stamp_ns = stamp_ns;
      c.valid = true;
      std::string error;
      if (!core_->validate_command(*mapping[k], c, error)) {
        reject_command(names[k] + ": " + error);
        return;
      }
      commands[k] = c;
    }

    if (any_enabled && !limits_verified_) {
      reject_command("limits_verified=false; real motion is intentionally blocked");
      return;
    }
    if (system_stop_on_any_disabled_joint_ && any_enabled && any_disabled) {
      reject_command("system_stop_on_any_disabled_joint=true and one or more joints are disabled");
      return;
    }

    if (!any_enabled) {
      core_->set_safety_permit(false, false);
      core_->disable_all();
      last_valid_safe_command_ns_ = stamp_ns;
      ++accepted_command_count_;
      last_command_reject_reason_.clear();
      return;
    }

    // The command safety gate is the authority boundary. A valid, enabled safe command
    // grants software motion permission; no separate impedance servo is used on hardware.
    core_->set_safety_permit(true, false);

    // Preflight every joint before changing any enabled state.
    for (std::size_t k = 0; k < n; ++k) {
      if (!static_cast<bool>(enabled[k])) continue;
      const auto states = core_->motor_states();
      if (*mapping[k] < states.size() && !states[*mapping[k]].enabled) {
        std::string reason;
        if (!core_->can_enable(*mapping[k], reason)) {
          reject_command(names[k] + ": cannot enable: " + reason);
          return;
        }
      }
    }

    // Submit all commands while motors are still in their previous enabled states.
    // Newly enabled motors do not transmit until set_enabled() below.
    for (std::size_t k = 0; k < n; ++k) {
      if (!static_cast<bool>(enabled[k])) continue;
      std::string error;
      if (!core_->submit_command(*mapping[k], commands[k], error)) {
        reject_command(names[k] + ": submit failed: " + error);
        return;
      }
    }

    // Apply enable mask only after the entire 23-joint command validated and was staged.
    for (std::size_t k = 0; k < n; ++k) {
      std::string error;
      if (static_cast<bool>(enabled[k])) {
        const auto states = core_->motor_states();
        if (*mapping[k] < states.size() && !states[*mapping[k]].enabled) {
          if (!core_->set_enabled(*mapping[k], true, ControlMode::hybrid, error)) {
            reject_command(names[k] + ": enable failed: " + error);
            return;
          }
        }
      } else {
        if (!core_->set_enabled(*mapping[k], false, ControlMode::disabled, error)) {
          reject_command(names[k] + ": disable failed: " + error);
          return;
        }
      }
    }

    last_valid_safe_command_ns_ = stamp_ns;
    ++accepted_command_count_;
    last_command_reject_reason_.clear();
  } catch (const std::exception & e) {
    reject_command(std::string("JointImpedanceCommand adapter/validation exception: ") + e.what());
  }
}

void EncosDriverNode::reject_command(const std::string & reason)
{
  ++rejected_command_count_;
  last_command_reject_reason_ = reason;
  if (core_) {
    core_->set_safety_permit(false, false);
    core_->disable_all();
  }
  RCLCPP_ERROR_THROTTLE(get_logger(), *get_clock(), 1000, "safe impedance command rejected: %s", reason.c_str());
}

void EncosDriverNode::watchdog_tick()
{
  if (!active_.load() || !core_) return;
  std::uint64_t last = 0U;
  bool first_timeout_report = false;
  {
    std::scoped_lock lock(command_mutex_);
    last = last_valid_safe_command_ns_;
    if (last != 0U) {
      const auto now_ns = monotonic_now_ns();
      if (now_ns - last > static_cast<std::uint64_t>(safe_command_timeout_ms_) * 1000000ULL &&
          last_command_reject_reason_ != "safe command watchdog timeout") {
        last_command_reject_reason_ = "safe command watchdog timeout";
        first_timeout_report = true;
      }
    }
  }
  if (last == 0U) {
    core_->set_safety_permit(false, false);
    return;
  }
  const auto now_ns = monotonic_now_ns();
  if (now_ns - last > static_cast<std::uint64_t>(safe_command_timeout_ms_) * 1000000ULL) {
    core_->set_safety_permit(false, false);
    core_->disable_all();
    if (first_timeout_report) {
      RCLCPP_ERROR(get_logger(), "safe command watchdog timeout (%u ms): all ENCOS motion disabled", safe_command_timeout_ms_);
    }
  }
}

void EncosDriverNode::publish_state()
{
  if (!active_.load() || !core_) return;
  const auto states = core_->motor_states();
  const auto buses = core_->bus_states();
  const auto stamp = now();
  const double nan = std::numeric_limits<double>::quiet_NaN();
  std::uint64_t accepted_commands = 0U;
  std::uint64_t rejected_commands = 0U;
  std::uint64_t last_safe_ns = 0U;
  std::string last_reject;
  {
    std::scoped_lock lock(command_mutex_);
    accepted_commands = accepted_command_count_;
    rejected_commands = rejected_command_count_;
    last_safe_ns = last_valid_safe_command_ns_;
    last_reject = last_command_reject_reason_;
  }

  sensor_msgs::msg::JointState js;
  js.header.stamp = stamp;
  js.name.reserve(states.size());
  js.position.reserve(states.size());
  js.velocity.reserve(states.size());
  js.effort.reserve(states.size());
  for (const auto & s : states) {
    js.name.push_back(s.joint_name);
    const bool state_valid = s.feedback_valid && s.communication_online && (!s.enabled || s.feedback_fresh);
    js.position.push_back(state_valid ? s.position_rad : nan);
    js.velocity.push_back(state_valid ? s.velocity_rad_s : nan);
    js.effort.push_back((state_valid && torque_constants_verified_) ? s.estimated_torque_nm : nan);
  }
  joint_pub_->publish(js);

  encos_interfaces::msg::ActuatorStateArray aa;
  aa.header.stamp = stamp;
  aa.state_sequence = ++state_sequence_;
  aa.complete_snapshot = states.size() == core_->config().joints.size();
  aa.all_required_feedback_fresh = true;
  aa.maximum_feedback_age_s = 0.0;
  for (std::size_t i = 0; i < states.size(); ++i) {
    const auto & s = states[i];
    encos_interfaces::msg::ActuatorState a;
    a.joint_name = s.joint_name;
    a.actuator_id = s.actuator_id;
    a.can_interface = s.can_interface;
    a.actuator_model = core_->config().joints[i].actuator_model;
    a.actuator_state = static_cast<std::uint8_t>(s.motion_state);
    a.control_mode = static_cast<std::uint8_t>(s.control_mode);
    a.configured = true;
    a.communication_online = s.communication_online;
    a.feedback_valid = s.feedback_valid;
    a.feedback_fresh = s.feedback_fresh;
    a.command_fresh = s.command_fresh;
    a.safety_permit = core_->safety_permitted();
    a.position_rad = s.feedback_valid ? s.position_rad : nan;
    a.velocity_rad_s = s.feedback_valid ? s.velocity_rad_s : nan;
    a.current_a = s.current_a;
    a.estimated_torque_nm = torque_constants_verified_ ? s.estimated_torque_nm : nan;
    a.motor_temperature_c = s.motor_temperature_c;
    a.mos_temperature_c = s.mos_temperature_c;
    a.effective_current_limit_a = core_->config().joints[i].current_max_a;
    a.effective_torque_limit_nm = core_->config().joints[i].torque_max_nm;
    a.thermal_derating_factor = 1.0;
    a.raw_encos_fault = s.raw_fault;
    a.project_fault_code = s.raw_fault;
    a.fault_severity = s.fault_latched ? 2U : 0U;
    a.fault_active = s.fault_active;
    a.fault_latched = s.fault_latched;
    a.feedback_age_s = s.feedback_age_s;
    a.command_age_s = s.command_age_s;
    a.rx_count = s.rx_count;
    a.tx_count = s.tx_count;
    a.timeout_count = s.timeout_count;
    a.invalid_frame_count = s.invalid_frame_count;
    aa.maximum_feedback_age_s = std::max(aa.maximum_feedback_age_s, s.feedback_age_s);
    aa.all_required_feedback_fresh = aa.all_required_feedback_fresh && (s.enabled ? s.feedback_fresh : s.feedback_valid);
    aa.actuators.push_back(std::move(a));
  }
  actuator_pub_->publish(aa);

  encos_interfaces::msg::CanBusStateArray ba;
  ba.header.stamp = stamp;
  for (const auto & s : buses) {
    encos_interfaces::msg::CanBusState b;
    b.interface_name = s.interface_name;
    b.bitrate = s.bitrate;
    b.state = !s.link_up ? encos_interfaces::msg::CanBusState::STATE_DOWN :
      (s.bus_off ? encos_interfaces::msg::CanBusState::STATE_BUS_OFF : encos_interfaces::msg::CanBusState::STATE_ERROR_ACTIVE);
    b.link_up = s.link_up;
    b.bus_off = s.bus_off;
    b.rx_frames = s.rx_frames;
    b.tx_frames = s.tx_frames;
    b.rx_errors = s.rx_errors;
    b.tx_errors = s.tx_errors;
    b.dropped_frames = s.dropped_frames;
    b.last_rx_age_s = s.last_rx_age_s;
    b.last_tx_age_s = s.last_tx_age_s;
    b.assigned_actuator_count = s.assigned_actuator_count;
    ba.buses.push_back(std::move(b));
  }
  bus_pub_->publish(ba);

  encos_interfaces::msg::DriverState ds;
  ds.header.stamp = stamp;
  ds.lifecycle_active = true;
  ds.safety_permit = core_->safety_permitted();
  ds.estop_active = core_->estop_active();
  ds.safe_command_received = last_safe_ns != 0U;
  const auto now_ns = monotonic_now_ns();
  ds.safe_command_fresh = last_safe_ns != 0U &&
    now_ns - last_safe_ns <= static_cast<std::uint64_t>(safe_command_timeout_ms_) * 1000000ULL;
  ds.configured_actuator_count = static_cast<std::uint32_t>(states.size());
  ds.accepted_safe_command_count = accepted_commands;
  ds.rejected_safe_command_count = rejected_commands;
  ds.safe_command_topic = safe_command_topic_;
  ds.joint_state_topic = joint_state_topic_;
  ds.last_reject_reason = last_reject;
  for (const auto & s : states) {
    if (s.communication_online) ++ds.online_actuator_count;
    if (s.enabled) ++ds.enabled_actuator_count;
    if (s.fault_latched) ++ds.faulted_actuator_count;
  }
  ds.active_fault_count = static_cast<std::uint16_t>(ds.faulted_actuator_count);
  if (ds.estop_active) ds.state = encos_interfaces::msg::DriverState::STATE_EMERGENCY_STOPPED;
  else if (ds.faulted_actuator_count) ds.state = encos_interfaces::msg::DriverState::STATE_FAULT;
  else if (ds.enabled_actuator_count) ds.state = encos_interfaces::msg::DriverState::STATE_HEALTHY_ENABLED;
  else if (ds.online_actuator_count < ds.configured_actuator_count) ds.state = encos_interfaces::msg::DriverState::STATE_DEGRADED;
  else ds.state = encos_interfaces::msg::DriverState::STATE_HEALTHY_DISABLED;
  std::ostringstream summary;
  summary << "safe_input=" << safe_command_topic_ << "; joint_output=" << joint_state_topic_
          << "; accepted=" << accepted_commands << "; rejected=" << rejected_commands;
  if (!limits_verified_) summary << "; MOTION_BLOCKED limits_verified=false";
  if (!last_reject.empty()) summary << "; last_reject=" << last_reject;
  ds.summary = summary.str();
  driver_pub_->publish(ds);

  publish_fault_events(states);
  publish_diagnostics(states, buses);
}

void EncosDriverNode::publish_fault_events(const std::vector<MotorState> & states)
{
  if (previous_fault_latched_.size() != states.size()) previous_fault_latched_.assign(states.size(), false);
  if (previous_enabled_.size() != states.size()) previous_enabled_.assign(states.size(), false);
  for (std::size_t i = 0; i < states.size(); ++i) {
    const auto & s = states[i];
    if (s.fault_latched != previous_fault_latched_[i]) {
      encos_interfaces::msg::FaultEvent ev;
      ev.header.stamp = now();
      ev.event_sequence = ++fault_event_sequence_;
      ev.event_type = s.fault_latched ? encos_interfaces::msg::FaultEvent::EVENT_RAISED : encos_interfaces::msg::FaultEvent::EVENT_CLEARED;
      ev.joint_name = s.joint_name;
      ev.actuator_id = s.actuator_id;
      ev.can_interface = s.can_interface;
      ev.project_fault_code = s.raw_fault;
      ev.raw_encos_fault = s.raw_fault;
      ev.severity = s.fault_latched ? 2U : 0U;
      ev.previous_actuator_state = previous_enabled_[i] ? static_cast<std::uint8_t>(MotionState::enabled) : static_cast<std::uint8_t>(MotionState::disabled);
      ev.new_actuator_state = static_cast<std::uint8_t>(s.motion_state);
      ev.active = s.fault_active;
      ev.latched = s.fault_latched;
      ev.description = s.fault_latched ? fault_description(s.raw_fault) : "fault latch cleared";
      fault_pub_->publish(ev);
      previous_fault_latched_[i] = s.fault_latched;
    }
    previous_enabled_[i] = s.enabled;
  }
}

void EncosDriverNode::publish_diagnostics(
  const std::vector<MotorState> & states, const std::vector<BusState> & buses)
{
  diagnostic_msgs::msg::DiagnosticArray out;
  out.header.stamp = now();
  std::uint64_t accepted_commands = 0U;
  std::uint64_t rejected_commands = 0U;
  std::string last_reject;
  {
    std::scoped_lock lock(command_mutex_);
    accepted_commands = accepted_command_count_;
    rejected_commands = rejected_command_count_;
    last_reject = last_command_reject_reason_;
  }

  diagnostic_msgs::msg::DiagnosticStatus driver;
  driver.name = "encos_driver/robot1";
  driver.hardware_id = "Robot1_ENCOS_23";
  std::size_t online = 0, enabled = 0, faulted = 0, fresh = 0;
  for (const auto & s : states) {
    online += s.communication_online ? 1U : 0U;
    enabled += s.enabled ? 1U : 0U;
    faulted += s.fault_latched ? 1U : 0U;
    fresh += s.feedback_fresh ? 1U : 0U;
  }
  if (faulted > 0U) { driver.level = diagnostic_msgs::msg::DiagnosticStatus::ERROR; driver.message = "one or more ENCOS faults latched"; }
  else if (online != states.size()) { driver.level = diagnostic_msgs::msg::DiagnosticStatus::WARN; driver.message = "not all configured ENCOS motors are online"; }
  else if (!limits_verified_) { driver.level = diagnostic_msgs::msg::DiagnosticStatus::WARN; driver.message = "communication healthy; motion blocked until limits_verified=true"; }
  else { driver.level = diagnostic_msgs::msg::DiagnosticStatus::OK; driver.message = "ENCOS driver healthy"; }
  add_kv(driver, "safe_command_topic", safe_command_topic_);
  add_kv(driver, "joint_state_topic", joint_state_topic_);
  add_kv(driver, "online_motors", std::to_string(online) + "/" + std::to_string(states.size()));
  add_kv(driver, "enabled_motors", std::to_string(enabled));
  add_kv(driver, "fresh_feedback_motors", std::to_string(fresh));
  add_kv(driver, "accepted_safe_commands", std::to_string(accepted_commands));
  add_kv(driver, "rejected_safe_commands", std::to_string(rejected_commands));
  add_kv(driver, "last_reject", last_reject);
  add_kv(driver, "limits_verified", limits_verified_ ? "true" : "false");
  add_kv(driver, "torque_constants_verified", torque_constants_verified_ ? "true" : "false");
  out.status.push_back(std::move(driver));

  for (const auto & b : buses) {
    diagnostic_msgs::msg::DiagnosticStatus d;
    d.name = "encos_driver/can/" + b.interface_name;
    d.hardware_id = b.interface_name;
    if (!b.link_up || b.bus_off) { d.level = diagnostic_msgs::msg::DiagnosticStatus::ERROR; d.message = b.bus_off ? "CAN bus-off" : "CAN interface down"; }
    else if (b.rx_errors || b.tx_errors) { d.level = diagnostic_msgs::msg::DiagnosticStatus::WARN; d.message = "CAN interface has errors"; }
    else { d.level = diagnostic_msgs::msg::DiagnosticStatus::OK; d.message = "CAN interface healthy"; }
    add_kv(d, "bitrate", std::to_string(b.bitrate));
    add_kv(d, "tx_frames", std::to_string(b.tx_frames));
    add_kv(d, "rx_frames", std::to_string(b.rx_frames));
    add_kv(d, "tx_errors", std::to_string(b.tx_errors));
    add_kv(d, "rx_errors", std::to_string(b.rx_errors));
    add_kv(d, "assigned_actuators", std::to_string(b.assigned_actuator_count));
    out.status.push_back(std::move(d));
  }

  diagnostics_pub_->publish(out);
}

bool EncosDriverNode::all_motors_disabled() const
{
  if (!core_) return true;
  for (const auto & s : core_->motor_states()) if (s.enabled) return false;
  return true;
}

std::optional<std::size_t> EncosDriverNode::find_joint_by_address(
  const std::string & can_interface, std::uint16_t motor_id) const
{
  if (!core_) return std::nullopt;
  for (std::size_t i = 0; i < core_->config().joints.size(); ++i) {
    const auto & j = core_->config().joints[i];
    const auto & bus = core_->config().buses[j.bus_index];
    if (j.actuator_id == motor_id && bus.interface_name == can_interface) return i;
  }
  return std::nullopt;
}

std::vector<std::size_t> EncosDriverNode::select_joints(
  const std::string & group_name, const std::vector<std::string> & names, std::string & error) const
{
  std::vector<std::size_t> result;
  if (!core_) { error = "driver not configured"; return result; }
  if (!group_name.empty() && !names.empty()) { error = "use group_name or joint_names, not both"; return result; }
  if (!names.empty()) {
    std::set<std::size_t> unique;
    for (const auto & name : names) {
      const auto ji = core_->joint_index(name);
      if (!ji) { error = "unknown joint: " + name; return {}; }
      if (unique.insert(*ji).second) result.push_back(*ji);
    }
    return result;
  }
  const std::string group = group_name.empty() ? "all" : group_name;
  for (std::size_t i = 0; i < core_->config().joints.size(); ++i) {
    if (group == "all" || core_->config().joints[i].group_name == group) result.push_back(i);
  }
  if (result.empty()) error = "unknown/empty group: " + group;
  return result;
}

std::uint64_t EncosDriverNode::monotonic_now_ns() const
{
  return static_cast<std::uint64_t>(
    std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::steady_clock::now().time_since_epoch()).count());
}

}  // namespace encos_driver
