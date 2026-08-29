#include <chrono>
#include <limits>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"

using namespace std::chrono_literals;

class PelvisImuVirtualFixture : public rclcpp::Node
{
public:
  PelvisImuVirtualFixture()
  : Node("pelvis_imu_virtual_fixture")
  {
    declare_parameter<bool>(
      "enabled",
      true);

    declare_parameter<std::string>(
      "fault_mode",
      "normal");

    publisher_ =
      create_publisher<sensor_msgs::msg::Imu>(
        "/microstrain/imu/data",
        rclcpp::SensorDataQoS());

    timer_ =
      create_wall_timer(
        4ms,
        std::bind(
          &PelvisImuVirtualFixture::publishImu,
          this));

    RCLCPP_INFO(
      get_logger(),
      "Virtual pelvis IMU running at nominal 250 Hz");

    RCLCPP_INFO(
      get_logger(),
      "fault_mode options:");

    RCLCPP_INFO(
      get_logger(),
      "normal | wrong_frame | zero_stamp | nan | zero_quaternion");
  }

private:
  void publishImu()
  {
    const bool enabled =
      get_parameter("enabled").as_bool();

    if (!enabled) {
      return;
    }

    const std::string fault_mode =
      get_parameter("fault_mode").as_string();

    sensor_msgs::msg::Imu msg;

    msg.header.stamp =
      now();

    msg.header.frame_id =
      "pelvis_imu_link";

    msg.orientation.x = 0.0;
    msg.orientation.y = 0.0;
    msg.orientation.z = 0.0;
    msg.orientation.w = 1.0;

    msg.angular_velocity.x = 0.0;
    msg.angular_velocity.y = 0.0;
    msg.angular_velocity.z = 0.0;

    msg.linear_acceleration.x = 0.0;
    msg.linear_acceleration.y = 0.0;
    msg.linear_acceleration.z = 9.80665;

    msg.orientation_covariance = {
      0.01, 0.0, 0.0,
      0.0, 0.01, 0.0,
      0.0, 0.0, 0.01
    };

    msg.angular_velocity_covariance = {
      0.001, 0.0, 0.0,
      0.0, 0.001, 0.0,
      0.0, 0.0, 0.001
    };

    msg.linear_acceleration_covariance = {
      0.01, 0.0, 0.0,
      0.0, 0.01, 0.0,
      0.0, 0.0, 0.01
    };

    if (fault_mode == "wrong_frame") {
      msg.header.frame_id =
        "wrong_imu_frame";
    }

    if (fault_mode == "zero_stamp") {
      msg.header.stamp.sec = 0;
      msg.header.stamp.nanosec = 0;
    }

    if (fault_mode == "nan") {
      msg.orientation.x =
        std::numeric_limits<double>::quiet_NaN();
    }

    if (fault_mode == "zero_quaternion") {
      msg.orientation.x = 0.0;
      msg.orientation.y = 0.0;
      msg.orientation.z = 0.0;
      msg.orientation.w = 0.0;
    }

    publisher_->publish(
      msg);
  }

  rclcpp::Publisher<
    sensor_msgs::msg::Imu>::SharedPtr
    publisher_;

  rclcpp::TimerBase::SharedPtr
    timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);

  rclcpp::spin(
    std::make_shared<PelvisImuVirtualFixture>());

  rclcpp::shutdown();

  return 0;
}
