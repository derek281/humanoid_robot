#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/joint_state.hpp"


class WbpcControllerNode : public rclcpp::Node
{
public:

  WbpcControllerNode()
  : Node("humanoid_wbpc_controller_node")
  {

    joint_state_subscriber_ =
      this->create_subscription<sensor_msgs::msg::JointState>(
        "/joint_states",
        10,
        std::bind(
          &WbpcControllerNode::joint_state_callback,
          this,
          std::placeholders::_1));

    RCLCPP_INFO(
      this->get_logger(),
      "WBPC controller node started");

  }


private:

  void joint_state_callback(
    const sensor_msgs::msg::JointState::SharedPtr msg)
  {

    last_joint_count_ = msg->name.size();

  }


  rclcpp::Subscription<
    sensor_msgs::msg::JointState>::SharedPtr
    joint_state_subscriber_;


  size_t last_joint_count_{0};

};


int main(
  int argc,
  char ** argv)
{

  rclcpp::init(argc, argv);

  auto node =
    std::make_shared<WbpcControllerNode>();

  rclcpp::spin(node);

  rclcpp::shutdown();

  return 0;

}
