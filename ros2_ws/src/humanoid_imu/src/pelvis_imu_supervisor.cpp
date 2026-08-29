#include <chrono>
#include <cmath>
#include <cstdint>
#include <deque>
#include <iomanip>
#include <memory>
#include <sstream>
#include <string>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"
#include "std_srvs/srv/trigger.hpp"

class PelvisImuSupervisor : public rclcpp::Node
{
public:
  PelvisImuSupervisor()
  : Node("pelvis_imu_supervisor"),
    start_steady_(std::chrono::steady_clock::now())
  {
    topic_ = declare_parameter<std::string>(
      "topic",
      "/pelvis_imu_broadcaster/imu");

    expected_frame_ = declare_parameter<std::string>(
      "expected_frame",
      "pelvis_link");

    rate_min_hz_ = declare_parameter<double>(
      "rate_min_hz",
      225.0);

    rate_max_hz_ = declare_parameter<double>(
      "rate_max_hz",
      275.0);

    warning_age_ms_ = declare_parameter<double>(
      "warning_age_ms",
      12.0);

    fault_age_ms_ = declare_parameter<double>(
      "fault_age_ms",
      40.0);

    future_tolerance_ms_ = declare_parameter<double>(
      "future_tolerance_ms",
      10.0);

    startup_grace_ms_ = declare_parameter<double>(
      "startup_grace_ms",
      1000.0);

    auto qos = rclcpp::QoS(rclcpp::KeepLast(10));
    qos.reliable();
    qos.durability_volatile();

    subscription_ =
      create_subscription<sensor_msgs::msg::Imu>(
        topic_,
        qos,
        std::bind(
          &PelvisImuSupervisor::imuCallback,
          this,
          std::placeholders::_1));

    diagnostics_pub_ =
      create_publisher<diagnostic_msgs::msg::DiagnosticArray>(
        "/diagnostics",
        10);

    status_service_ =
      create_service<std_srvs::srv::Trigger>(
        "/pelvis_imu/get_status",
        std::bind(
          &PelvisImuSupervisor::statusService,
          this,
          std::placeholders::_1,
          std::placeholders::_2));

    timer_ =
      create_wall_timer(
        std::chrono::milliseconds(100),
        std::bind(
          &PelvisImuSupervisor::publishDiagnostics,
          this));

    RCLCPP_INFO(
      get_logger(),
      "Pelvis IMU supervisor started");

    RCLCPP_INFO(
      get_logger(),
      "Monitoring: %s",
      topic_.c_str());

    RCLCPP_INFO(
      get_logger(),
      "Healthy rate: %.1f .. %.1f Hz",
      rate_min_hz_,
      rate_max_hz_);

    RCLCPP_INFO(
      get_logger(),
      "Age thresholds: WARN %.1f ms, ERROR %.1f ms",
      warning_age_ms_,
      fault_age_ms_);
  }

private:
  struct Health
  {
    uint8_t level =
      diagnostic_msgs::msg::DiagnosticStatus::OK;

    std::string message = "OK";

    double rate_hz = 0.0;
    double age_ms = 0.0;

    size_t publisher_count = 0;
  };

  static bool finite(const double value)
  {
    return std::isfinite(value);
  }

  static bool finiteImu(
    const sensor_msgs::msg::Imu & msg)
  {
    return
      finite(msg.orientation.x) &&
      finite(msg.orientation.y) &&
      finite(msg.orientation.z) &&
      finite(msg.orientation.w) &&

      finite(msg.angular_velocity.x) &&
      finite(msg.angular_velocity.y) &&
      finite(msg.angular_velocity.z) &&

      finite(msg.linear_acceleration.x) &&
      finite(msg.linear_acceleration.y) &&
      finite(msg.linear_acceleration.z);
  }

  static double quaternionNorm(
    const sensor_msgs::msg::Imu & msg)
  {
    return std::sqrt(
      msg.orientation.x * msg.orientation.x +
      msg.orientation.y * msg.orientation.y +
      msg.orientation.z * msg.orientation.z +
      msg.orientation.w * msg.orientation.w);
  }

  double calculateRate() const
  {
    if (reception_times_.size() < 2) {
      return 0.0;
    }

    const double seconds =
      std::chrono::duration<double>(
        reception_times_.back() -
        reception_times_.front()).count();

    if (seconds <= 0.0) {
      return 0.0;
    }

    return
      static_cast<double>(
        reception_times_.size() - 1) /
      seconds;
  }

  void imuCallback(
    const sensor_msgs::msg::Imu::SharedPtr msg)
  {
    latest_msg_ = *msg;
    have_message_ = true;

    const auto now_steady =
      std::chrono::steady_clock::now();

    reception_times_.push_back(
      now_steady);

    while (!reception_times_.empty()) {
      const double age =
        std::chrono::duration<double>(
          now_steady -
          reception_times_.front()).count();

      if (age <= 1.0) {
        break;
      }

      reception_times_.pop_front();
    }
  }

  Health evaluateHealth()
  {
    Health health;

    health.publisher_count =
      count_publishers(topic_);

    if (health.publisher_count != 1) {
      health.level =
        diagnostic_msgs::msg::DiagnosticStatus::ERROR;

      health.message =
        "Canonical IMU publisher count is not 1";

      return health;
    }

    if (!have_message_) {
      const double startup_ms =
        std::chrono::duration<double, std::milli>(
          std::chrono::steady_clock::now() -
          start_steady_).count();

      if (startup_ms > startup_grace_ms_) {
        health.level =
          diagnostic_msgs::msg::DiagnosticStatus::ERROR;

        health.message =
          "No canonical IMU message received";
      } else {
        health.level =
          diagnostic_msgs::msg::DiagnosticStatus::WARN;

        health.message =
          "Waiting for first canonical IMU message";
      }

      return health;
    }

    health.rate_hz =
      calculateRate();

    const auto now_ros =
      get_clock()->now();

    const rclcpp::Time msg_stamp(
      latest_msg_.header.stamp,
      get_clock()->get_clock_type());

    health.age_ms =
      (now_ros - msg_stamp).seconds() *
      1000.0;

    if (latest_msg_.header.frame_id != expected_frame_) {
      health.level =
        diagnostic_msgs::msg::DiagnosticStatus::ERROR;

      health.message =
        "Canonical IMU frame_id mismatch";

      return health;
    }

    if (!finiteImu(latest_msg_)) {
      health.level =
        diagnostic_msgs::msg::DiagnosticStatus::ERROR;

      health.message =
        "Canonical IMU contains NaN or Inf";

      return health;
    }

    const double q_norm =
      quaternionNorm(latest_msg_);

    if (!finite(q_norm) ||
        q_norm < 0.98 ||
        q_norm > 1.02)
    {
      health.level =
        diagnostic_msgs::msg::DiagnosticStatus::ERROR;

      health.message =
        "Canonical IMU quaternion is not normalized";

      return health;
    }

    if (health.age_ms < -future_tolerance_ms_) {
      health.level =
        diagnostic_msgs::msg::DiagnosticStatus::ERROR;

      health.message =
        "Canonical IMU timestamp is too far in the future";

      return health;
    }

    if (health.age_ms > fault_age_ms_) {
      health.rate_hz = 0.0;

      health.level =
        diagnostic_msgs::msg::DiagnosticStatus::ERROR;

      health.message =
        "Canonical IMU data is stale";

      return health;
    }

    if (health.age_ms > warning_age_ms_) {
      health.level =
        diagnostic_msgs::msg::DiagnosticStatus::WARN;

      health.message =
        "Canonical IMU message age above warning threshold";

      return health;
    }

    /*
     * Wait for a reasonable number of samples before checking rate.
     */
    if (reception_times_.size() >= 20) {
      if (health.rate_hz < rate_min_hz_ ||
          health.rate_hz > rate_max_hz_)
      {
        health.level =
          diagnostic_msgs::msg::DiagnosticStatus::WARN;

        health.message =
          "Canonical IMU rate outside healthy range";

        return health;
      }
    }

    health.level =
      diagnostic_msgs::msg::DiagnosticStatus::OK;

    health.message =
      "Pelvis IMU healthy";

    return health;
  }

  static diagnostic_msgs::msg::KeyValue keyValue(
    const std::string & key,
    const std::string & value)
  {
    diagnostic_msgs::msg::KeyValue kv;

    kv.key = key;
    kv.value = value;

    return kv;
  }

  static std::string numberString(
    const double value,
    const int precision = 3)
  {
    std::ostringstream stream;

    stream
      << std::fixed
      << std::setprecision(precision)
      << value;

    return stream.str();
  }

  void publishDiagnostics()
  {
    const Health health =
      evaluateHealth();

    diagnostic_msgs::msg::DiagnosticArray array;

    array.header.stamp =
      get_clock()->now();

    diagnostic_msgs::msg::DiagnosticStatus status;

    status.level =
      health.level;

    status.name =
      "Layer 02-05 / Primary Pelvis IMU";

    status.hardware_id =
      "pelvis_imu";

    status.message =
      health.message;

    status.values.push_back(
      keyValue(
        "topic",
        topic_));

    status.values.push_back(
      keyValue(
        "expected_frame",
        expected_frame_));

    status.values.push_back(
      keyValue(
        "publisher_count",
        std::to_string(
          health.publisher_count)));

    status.values.push_back(
      keyValue(
        "rate_hz",
        numberString(
          health.rate_hz)));

    status.values.push_back(
      keyValue(
        "message_age_ms",
        numberString(
          health.age_ms)));

    if (have_message_) {
      status.values.push_back(
        keyValue(
          "actual_frame",
          latest_msg_.header.frame_id));

      status.values.push_back(
        keyValue(
          "quaternion_norm",
          numberString(
            quaternionNorm(
              latest_msg_),
            6)));
    }

    array.status.push_back(
      status);

    diagnostics_pub_->publish(
      array);
  }

  void statusService(
    const std::shared_ptr<std_srvs::srv::Trigger::Request>,
    std::shared_ptr<std_srvs::srv::Trigger::Response> response)
  {
    const Health health =
      evaluateHealth();

    response->success =
      health.level ==
      diagnostic_msgs::msg::DiagnosticStatus::OK;

    std::ostringstream stream;

    stream
      << health.message
      << "; rate="
      << std::fixed
      << std::setprecision(2)
      << health.rate_hz
      << " Hz"
      << "; age="
      << std::fixed
      << std::setprecision(2)
      << health.age_ms
      << " ms"
      << "; publishers="
      << health.publisher_count;

    response->message =
      stream.str();
  }

  std::string topic_;
  std::string expected_frame_;

  double rate_min_hz_;
  double rate_max_hz_;

  double warning_age_ms_;
  double fault_age_ms_;
  double future_tolerance_ms_;
  double startup_grace_ms_;

  bool have_message_ = false;

  sensor_msgs::msg::Imu latest_msg_;

  std::deque<
    std::chrono::steady_clock::time_point>
    reception_times_;

  std::chrono::steady_clock::time_point
    start_steady_;

  rclcpp::Subscription<
    sensor_msgs::msg::Imu>::SharedPtr
    subscription_;

  rclcpp::Publisher<
    diagnostic_msgs::msg::DiagnosticArray>::SharedPtr
    diagnostics_pub_;

  rclcpp::Service<
    std_srvs::srv::Trigger>::SharedPtr
    status_service_;

  rclcpp::TimerBase::SharedPtr
    timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);

  rclcpp::spin(
    std::make_shared<PelvisImuSupervisor>());

  rclcpp::shutdown();

  return 0;
}
