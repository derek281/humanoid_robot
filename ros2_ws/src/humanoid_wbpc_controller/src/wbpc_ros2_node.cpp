#include <memory>
#include <vector>
#include <string>


#include "rclcpp/rclcpp.hpp"

#include "sensor_msgs/msg/joint_state.hpp"

#include "trajectory_msgs/msg/joint_trajectory.hpp"
#include "trajectory_msgs/msg/joint_trajectory_point.hpp"


#include "humanoid_wbpc_controller/wbpc_joint_state_adapter.hpp"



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


    reference_publisher_ =
      this->create_publisher<trajectory_msgs::msg::JointTrajectory>(
        "/humanoid/control/wbpc/reference",
        10);



    joint_state_subscriber_ =
      this->create_subscription<sensor_msgs::msg::JointState>(
        "/joint_states",
        10,
        std::bind(
          &WbpcRos2Node::joint_state_callback,
          this,
          std::placeholders::_1));


  }



private:


  void joint_state_callback(
    const sensor_msgs::msg::JointState::SharedPtr msg)
  {


    std::vector<double> position;

    std::vector<double> velocity;



    bool valid =
      adapter_.convert(
        *msg,
        position,
        velocity);



    if(!valid)
    {
      return;
    }



    trajectory_msgs::msg::JointTrajectory output;



    output.header.stamp =
      this->now();



    output.joint_names =
      adapter_joint_names();



    trajectory_msgs::msg::JointTrajectoryPoint point;



    point.positions =
      position;


    point.velocities =
      velocity;



    output.points.push_back(point);



    reference_publisher_->publish(output);



  }



  std::vector<std::string> adapter_joint_names()
  {

    return
    {

      "left_hip_yaw_joint",
      "left_hip_roll_joint",
      "left_hip_pitch_joint",
      "left_knee_joint",
      "left_ankle_pitch_joint",
      "left_ankle_roll_joint",

      "right_hip_yaw_joint",
      "right_hip_roll_joint",
      "right_hip_pitch_joint",
      "right_knee_joint",
      "right_ankle_pitch_joint",
      "right_ankle_roll_joint",

      "waist_yaw_joint",

      "left_shoulder_pitch_joint",
      "left_shoulder_roll_joint",
      "left_shoulder_yaw_joint",
      "left_elbow_joint",

      "right_shoulder_pitch_joint",
      "right_shoulder_roll_joint",
      "right_shoulder_yaw_joint",
      "right_elbow_joint",

      "neck_yaw_joint",
      "neck_pitch_joint"

    };

  }



  WbpcJointStateAdapter adapter_;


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


  rclcpp::spin(node);


  rclcpp::shutdown();


  return 0;

}
