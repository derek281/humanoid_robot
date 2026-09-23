#include <memory>

#include "rclcpp/rclcpp.hpp"

#include "encos_calibration_runtime/calibration_runtime_node.hpp"

int main(
  int argc,
  char ** argv)
{
  rclcpp::init(
    argc,
    argv);

  auto node =
    std::make_shared<
      encos_calibration_runtime::
        CalibrationRuntimeNode>();

  node->initialize_action_client(
    node);

  rclcpp::spin(
    node);

  rclcpp::shutdown();

  return 0;
}
