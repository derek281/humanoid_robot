#include <memory>

#include "rclcpp/rclcpp.hpp"

#include "encos_calibration_supervisor/calibration_supervisor_node.hpp"

int main(
  int argc,
  char ** argv)
{
  rclcpp::init(
    argc,
    argv);

  auto node =
    std::make_shared<
      encos_calibration_supervisor::
        CalibrationSupervisorNode>();

  rclcpp::spin(
    node);

  rclcpp::shutdown();

  return 0;
}
