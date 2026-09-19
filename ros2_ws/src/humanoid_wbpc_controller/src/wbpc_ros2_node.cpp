#include <memory>

#include "rclcpp/rclcpp.hpp"

#include "sensor_msgs/msg/joint_state.hpp"
#include "trajectory_msgs/msg/joint_trajectory.hpp"


namespace humanoid_wbpc_controller
{


class WbpcRos2Node :
  public rclcpp::Node
{

public:

  WbpcRos2Node()
  :
    Node("humanoid_wbpc_controller_node")
  {

    joint_state_subscriber_ =
      this->create_subscription<sensor_msgs::msg::JointState>(
        "/joint_states",
        10,
        std::bind(
          &WbpcRos2Node::joint_state_callback,
          this,
          std::placeholders::_1));


    reference_publisher_ =
      this->create_publisher<trajectory_msgs::msg::JointTrajectory>(
        "/humanoid/control/wbpc/reference",
        10);

  }


private:

  void joint_state_callback(
    const sensor_msgs::msg::JointState::SharedPtr msg)
  {

    if(msg->position.size() != 23)
    {
      return;
    }


    trajectory_msgs::msg::JointTrajectory output;


    output.header.stamp =
      this->now();


    reference_publisher_->publish(
      output);

  }


  rclcpp::Subscription<
    sensor_msgs::msg::JointState>::SharedPtr
    joint_state_subscriber_;


  rclcpp::Publisher<
    trajectory_msgs::msg::JointTrajectory>::SharedPtr
    reference_publisher_;

};


}


int main(
  int argc,
  char ** argv)
{

  rclcpp::init(
    argc,
    argv);


  auto node =
    std::make_shared<
      humanoid_wbpc_controller::WbpcRos2Node>();


  rclcpp::spin(
    node);


  rclcpp::shutdown();


  return 0;

}
