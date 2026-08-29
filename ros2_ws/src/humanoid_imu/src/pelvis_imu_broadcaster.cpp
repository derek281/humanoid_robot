#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>
#include <array>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"

#include "tf2/LinearMath/Quaternion.h"
#include "tf2/LinearMath/Vector3.h"
#include "tf2/LinearMath/Matrix3x3.h"

class PelvisImuBroadcaster : public rclcpp::Node
{
public:
  PelvisImuBroadcaster()
  : Node("pelvis_imu_broadcaster"),
    last_stamp_ns_(-1)
  {
    input_topic_ = declare_parameter<std::string>(
      "input_topic",
      "/microstrain/imu/data");

    output_topic_ = declare_parameter<std::string>(
      "output_topic",
      "/pelvis_imu_broadcaster/imu");

    expected_input_frame_ = declare_parameter<std::string>(
      "expected_input_frame",
      "pelvis_imu_link");

    output_frame_ = declare_parameter<std::string>(
      "output_frame",
      "pelvis_link");

    const auto q_values =
      declare_parameter<std::vector<double>>(
        "pelvis_to_sensor_quaternion_xyzw",
        std::vector<double>{0.0, 0.0, 0.0, 1.0});

    if (q_values.size() != 4) {
      throw std::runtime_error(
        "pelvis_to_sensor_quaternion_xyzw must contain exactly 4 values");
    }

    q_pelvis_sensor_.setValue(
      q_values[0],
      q_values[1],
      q_values[2],
      q_values[3]);

    if (q_pelvis_sensor_.length2() < 1e-12) {
      throw std::runtime_error(
        "pelvis_to_sensor_quaternion_xyzw must not be zero");
    }

    q_pelvis_sensor_.normalize();

    auto output_qos = rclcpp::QoS(rclcpp::KeepLast(10));
    output_qos.reliable();
    output_qos.durability_volatile();

    publisher_ =
      create_publisher<sensor_msgs::msg::Imu>(
        output_topic_,
        output_qos);

    subscription_ =
      create_subscription<sensor_msgs::msg::Imu>(
        input_topic_,
        rclcpp::SensorDataQoS(),
        std::bind(
          &PelvisImuBroadcaster::imuCallback,
          this,
          std::placeholders::_1));

    RCLCPP_INFO(
      get_logger(),
      "Pelvis IMU broadcaster started");

    RCLCPP_INFO(
      get_logger(),
      "Input : %s",
      input_topic_.c_str());

    RCLCPP_INFO(
      get_logger(),
      "Output: %s",
      output_topic_.c_str());

    RCLCPP_INFO(
      get_logger(),
      "Input frame : %s",
      expected_input_frame_.c_str());

    RCLCPP_INFO(
      get_logger(),
      "Output frame: %s",
      output_frame_.c_str());
  }

private:
  static bool finite(double value)
  {
    return std::isfinite(value);
  }

  static bool allFinite(const sensor_msgs::msg::Imu & msg)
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

  static int64_t stampToNanoseconds(
    const builtin_interfaces::msg::Time & stamp)
  {
    return
      static_cast<int64_t>(stamp.sec) * 1000000000LL +
      static_cast<int64_t>(stamp.nanosec);
  }

  std::array<double, 9> rotateCovariance(
    const std::array<double, 9> & covariance) const
  {
    if (covariance[0] < 0.0) {
      return covariance;
    }

    tf2::Matrix3x3 r(q_pelvis_sensor_);

    double input[3][3];
    double output[3][3];

    for (int row = 0; row < 3; ++row) {
      for (int col = 0; col < 3; ++col) {
        input[row][col] =
          covariance[row * 3 + col];
      }
    }

    for (int row = 0; row < 3; ++row) {
      for (int col = 0; col < 3; ++col) {

        output[row][col] = 0.0;

        for (int i = 0; i < 3; ++i) {
          for (int j = 0; j < 3; ++j) {
            output[row][col] +=
              r[row][i] *
              input[i][j] *
              r[col][j];
          }
        }
      }
    }

    std::array<double, 9> result{};

    for (int row = 0; row < 3; ++row) {
      for (int col = 0; col < 3; ++col) {
        result[row * 3 + col] =
          output[row][col];
      }
    }

    return result;
  }

  void imuCallback(
    const sensor_msgs::msg::Imu::SharedPtr msg)
  {
    if (msg->header.frame_id != expected_input_frame_) {
      RCLCPP_WARN_THROTTLE(
        get_logger(),
        *get_clock(),
        2000,
        "Rejecting IMU: frame '%s', expected '%s'",
        msg->header.frame_id.c_str(),
        expected_input_frame_.c_str());
      return;
    }

    const int64_t stamp_ns =
      stampToNanoseconds(msg->header.stamp);

    if (stamp_ns <= 0) {
      RCLCPP_WARN_THROTTLE(
        get_logger(),
        *get_clock(),
        2000,
        "Rejecting IMU: zero/invalid timestamp");
      return;
    }

    if (last_stamp_ns_ >= 0 &&
        stamp_ns <= last_stamp_ns_)
    {
      RCLCPP_WARN_THROTTLE(
        get_logger(),
        *get_clock(),
        2000,
        "Rejecting IMU: timestamp did not increase");
      return;
    }

    if (!allFinite(*msg)) {
      RCLCPP_WARN_THROTTLE(
        get_logger(),
        *get_clock(),
        2000,
        "Rejecting IMU: NaN or Inf detected");
      return;
    }

    tf2::Quaternion q_world_sensor(
      msg->orientation.x,
      msg->orientation.y,
      msg->orientation.z,
      msg->orientation.w);

    if (q_world_sensor.length2() < 1e-12) {
      RCLCPP_WARN_THROTTLE(
        get_logger(),
        *get_clock(),
        2000,
        "Rejecting IMU: zero quaternion");
      return;
    }

    q_world_sensor.normalize();

    /*
     * q_pelvis_sensor_ describes the fixed orientation of the
     * sensor frame relative to pelvis_link.
     *
     * Incoming:
     *   q_world_sensor
     *
     * Required canonical orientation:
     *   q_world_pelvis
     *
     * R_W_S = R_W_P * R_P_S
     *
     * Therefore:
     *   R_W_P = R_W_S * inverse(R_P_S)
     */
    tf2::Quaternion q_world_pelvis =
      q_world_sensor *
      q_pelvis_sensor_.inverse();

    q_world_pelvis.normalize();

    /*
     * Rotate sensor-frame vectors into pelvis_link.
     */
    tf2::Vector3 gyro_sensor(
      msg->angular_velocity.x,
      msg->angular_velocity.y,
      msg->angular_velocity.z);

    tf2::Vector3 accel_sensor(
      msg->linear_acceleration.x,
      msg->linear_acceleration.y,
      msg->linear_acceleration.z);

    const tf2::Vector3 gyro_pelvis =
      tf2::quatRotate(
        q_pelvis_sensor_,
        gyro_sensor);

    const tf2::Vector3 accel_pelvis =
      tf2::quatRotate(
        q_pelvis_sensor_,
        accel_sensor);

    sensor_msgs::msg::Imu output;

    /*
     * Preserve measurement timestamp exactly.
     */
    output.header.stamp =
      msg->header.stamp;

    output.header.frame_id =
      output_frame_;

    output.orientation.x =
      q_world_pelvis.x();

    output.orientation.y =
      q_world_pelvis.y();

    output.orientation.z =
      q_world_pelvis.z();

    output.orientation.w =
      q_world_pelvis.w();

    output.angular_velocity.x =
      gyro_pelvis.x();

    output.angular_velocity.y =
      gyro_pelvis.y();

    output.angular_velocity.z =
      gyro_pelvis.z();

    output.linear_acceleration.x =
      accel_pelvis.x();

    output.linear_acceleration.y =
      accel_pelvis.y();

    output.linear_acceleration.z =
      accel_pelvis.z();

    output.orientation_covariance =
      rotateCovariance(
        msg->orientation_covariance);

    output.angular_velocity_covariance =
      rotateCovariance(
        msg->angular_velocity_covariance);

    output.linear_acceleration_covariance =
      rotateCovariance(
        msg->linear_acceleration_covariance);

    last_stamp_ns_ = stamp_ns;

    publisher_->publish(output);
  }

  std::string input_topic_;
  std::string output_topic_;
  std::string expected_input_frame_;
  std::string output_frame_;

  tf2::Quaternion q_pelvis_sensor_;

  int64_t last_stamp_ns_;

  rclcpp::Publisher<sensor_msgs::msg::Imu>::SharedPtr
    publisher_;

  rclcpp::Subscription<sensor_msgs::msg::Imu>::SharedPtr
    subscription_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);

  rclcpp::spin(
    std::make_shared<PelvisImuBroadcaster>());

  rclcpp::shutdown();

  return 0;
}
