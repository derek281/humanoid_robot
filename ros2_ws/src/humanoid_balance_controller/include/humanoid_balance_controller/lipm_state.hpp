#ifndef HUMANOID_BALANCE_CONTROLLER_LIPM_STATE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_LIPM_STATE_HPP_


#include <Eigen/Core>



namespace humanoid_balance_controller
{


struct LIPMState
{

    Eigen::Vector2d com_position;

    Eigen::Vector2d com_velocity;


    Eigen::Vector2d support_point;


    Eigen::Vector2d com_acceleration;


    double com_height;


    double omega0;



    LIPMState()
    :

    com_position(
        Eigen::Vector2d::Zero()
    ),

    com_velocity(
        Eigen::Vector2d::Zero()
    ),

    support_point(
        Eigen::Vector2d::Zero()
    ),

    com_acceleration(
        Eigen::Vector2d::Zero()
    ),

    com_height(0.85),

    omega0(0.0)

    {}

};


}


#endif
