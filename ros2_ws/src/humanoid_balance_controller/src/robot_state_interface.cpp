#include "humanoid_balance_controller/robot_state_interface.hpp"


#include <cmath>



namespace humanoid_balance_controller
{


RobotStateInterface::RobotStateInterface()
{

}



bool RobotStateInterface::check_joint_state(
    const sensor_msgs::msg::JointState &msg
)
{

    if(msg.name.empty())
    {
        return false;
    }


    if(msg.position.empty())
    {
        return false;
    }


    for(
        auto value : msg.position
    )
    {

        if(!std::isfinite(value))
        {
            return false;
        }

    }


    return true;

}



bool RobotStateInterface::update_joint_state(
    const sensor_msgs::msg::JointState &msg
)
{

    if(!check_joint_state(msg))
    {

        state_.joint_state_valid = false;

        return false;

    }



    state_.joint_position =
        msg.position;



    if(!msg.velocity.empty())
    {

        state_.joint_velocity =
            msg.velocity;

    }



    state_.stamp =
        rclcpp::Time(
            msg.header.stamp
        );



    state_.joint_state_valid = true;


    return true;

}



bool RobotStateInterface::update_imu(
    const sensor_msgs::msg::Imu &msg
)
{

    state_.pelvis_angular_velocity.x()
        =
        msg.angular_velocity.x;


    state_.pelvis_angular_velocity.y()
        =
        msg.angular_velocity.y;


    state_.pelvis_angular_velocity.z()
        =
        msg.angular_velocity.z;



    state_.imu_valid = true;


    return true;

}



bool RobotStateInterface::update_floating_base(
    const humanoid_control_msgs::msg::FloatingBaseState &msg
)
{

    (void)msg;


    state_.floating_base_valid = true;


    return true;

}



bool RobotStateInterface::update_contact(
    const humanoid_control_msgs::msg::ContactState &msg
)
{

    (void)msg;


    state_.contact_valid = true;


    return true;

}



bool RobotStateInterface::is_valid()
{

    state_.valid =
        state_.joint_state_valid
        &&
        state_.imu_valid
        &&
        state_.floating_base_valid
        &&
        state_.contact_valid;


    return state_.valid;

}



RobotState RobotStateInterface::get_state()
{

    return state_;

}


}
