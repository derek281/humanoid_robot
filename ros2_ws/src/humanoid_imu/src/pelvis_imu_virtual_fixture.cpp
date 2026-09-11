#include <chrono>
#include <cmath>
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
  : Node("pelvis_imu_virtual_fixture"),
    start_steady_(std::chrono::steady_clock::now())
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
      "normal | motion_test | wrong_frame | zero_stamp | nan | zero_quaternion");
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


    /*
     * motion_test
     *
     * Safe virtual-only visualization motion.
     * Produces slow, smooth roll / pitch / yaw motion so that
     * Dashboard attitude, Euler-angle and gyro displays can be
     * validated dynamically.
     *
     * "normal" remains the stationary acceptance fixture.
     */
    if (fault_mode == "motion_test") {

      constexpr double pi =
        3.14159265358979323846;

      constexpr double gravity =
        9.80665;


      const double t =
        std::chrono::duration<double>(
          std::chrono::steady_clock::now() -
          start_steady_).count();


      /*
       * Smooth Euler motion.
       *
       * Roll  : +/- 12 deg
       * Pitch : +/-  8 deg
       * Yaw   : +/- 20 deg
       */
      const double roll_amplitude =
        12.0 * pi / 180.0;

      const double pitch_amplitude =
        8.0 * pi / 180.0;

      const double yaw_amplitude =
        20.0 * pi / 180.0;


      const double roll_omega =
        2.0 * pi * 0.20;

      const double pitch_omega =
        2.0 * pi * 0.13;

      const double yaw_omega =
        2.0 * pi * 0.08;


      const double roll =
        roll_amplitude *
        std::sin(
          roll_omega * t);

      const double pitch =
        pitch_amplitude *
        std::sin(
          pitch_omega * t + 0.7);

      const double yaw =
        yaw_amplitude *
        std::sin(
          yaw_omega * t + 1.1);


      const double roll_dot =
        roll_amplitude *
        roll_omega *
        std::cos(
          roll_omega * t);

      const double pitch_dot =
        pitch_amplitude *
        pitch_omega *
        std::cos(
          pitch_omega * t + 0.7);

      const double yaw_dot =
        yaw_amplitude *
        yaw_omega *
        std::cos(
          yaw_omega * t + 1.1);


      /*
       * Euler RPY -> normalized quaternion.
       */
      const double cr =
        std::cos(
          roll * 0.5);

      const double sr =
        std::sin(
          roll * 0.5);

      const double cp =
        std::cos(
          pitch * 0.5);

      const double sp =
        std::sin(
          pitch * 0.5);

      const double cy =
        std::cos(
          yaw * 0.5);

      const double sy =
        std::sin(
          yaw * 0.5);


      msg.orientation.x =
        sr * cp * cy -
        cr * sp * sy;

      msg.orientation.y =
        cr * sp * cy +
        sr * cp * sy;

      msg.orientation.z =
        cr * cp * sy -
        sr * sp * cy;

      msg.orientation.w =
        cr * cp * cy +
        sr * sp * sy;


      /*
       * Euler rates -> body angular velocity.
       */
      msg.angular_velocity.x =
        roll_dot -
        yaw_dot *
        std::sin(
          pitch);

      msg.angular_velocity.y =
        pitch_dot *
        std::cos(
          roll)
        +
        yaw_dot *
        std::sin(
          roll) *
        std::cos(
          pitch);

      msg.angular_velocity.z =
        -pitch_dot *
        std::sin(
          roll)
        +
        yaw_dot *
        std::cos(
          roll) *
        std::cos(
          pitch);


      /*
       * Gravity vector expressed in the tilted IMU/body frame.
       */
      msg.linear_acceleration.x =
        -gravity *
        std::sin(
          pitch);

      msg.linear_acceleration.y =
        gravity *
        std::sin(
          roll) *
        std::cos(
          pitch);

      msg.linear_acceleration.z =
        gravity *
        std::cos(
          roll) *
        std::cos(
          pitch);
    }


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

  std::chrono::steady_clock::time_point
    start_steady_;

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
