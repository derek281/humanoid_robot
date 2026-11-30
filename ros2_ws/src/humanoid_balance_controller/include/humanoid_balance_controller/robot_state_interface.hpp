#ifndef HUMANOID_BALANCE_CONTROLLER_ROBOT_STATE_INTERFACE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_ROBOT_STATE_INTERFACE_HPP_


#include "robot_state.hpp"


#include <sensor_msgs/msg/joint_state.hpp>

#include <sensor_msgs/msg/imu.hpp>


#include <humanoid_control_msgs/msg/floating_base_state.hpp>

#include <humanoid_control_msgs/msg/contact_state.hpp>



namespace humanoid_balance_controller
{


class RobotStateInterface
{


public:


    RobotStateInterface();



    bool update_joint_state(
        const sensor_msgs::msg::JointState &msg
    );



    bool update_imu(
        const sensor_msgs::msg::Imu &msg
    );



    bool update_floating_base(
        const humanoid_control_msgs::msg::FloatingBaseState &msg
    );



    bool update_contact(
        const humanoid_control_msgs::msg::ContactState &msg
    );



    bool is_valid();



    RobotState get_state();



private:


    RobotState state_;



    bool check_joint_state(
        const sensor_msgs::msg::JointState &msg
    );


};



}


#endif
