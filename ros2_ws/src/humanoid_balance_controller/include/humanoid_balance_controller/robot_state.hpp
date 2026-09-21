#ifndef HUMANOID_BALANCE_CONTROLLER_ROBOT_STATE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_ROBOT_STATE_HPP_


#include <vector>


#include <rclcpp/rclcpp.hpp>


#include <Eigen/Core>

#include <Eigen/Geometry>



namespace humanoid_balance_controller
{


struct RobotState
{

    rclcpp::Time stamp;


    std::vector<double> joint_position;


    std::vector<double> joint_velocity;



    Eigen::Vector3d pelvis_position;


    Eigen::Quaterniond pelvis_orientation;



    Eigen::Vector3d pelvis_linear_velocity;


    Eigen::Vector3d pelvis_angular_velocity;



    bool left_contact;


    bool right_contact;



    bool joint_state_valid;


    bool imu_valid;


    bool floating_base_valid;


    bool contact_valid;



    bool valid;



    RobotState()
    :
    pelvis_position(
        Eigen::Vector3d::Zero()
    ),

    pelvis_orientation(
        Eigen::Quaterniond::Identity()
    ),

    pelvis_linear_velocity(
        Eigen::Vector3d::Zero()
    ),

    pelvis_angular_velocity(
        Eigen::Vector3d::Zero()
    ),

    left_contact(false),

    right_contact(false),

    joint_state_valid(false),

    imu_valid(false),

    floating_base_valid(false),

    contact_valid(false),

    valid(false)

    {}

};


}


#endif
