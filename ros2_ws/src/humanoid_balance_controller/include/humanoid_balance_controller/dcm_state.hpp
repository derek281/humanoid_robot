#ifndef HUMANOID_BALANCE_CONTROLLER_DCM_STATE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_DCM_STATE_HPP_


#include <Eigen/Core>



namespace humanoid_balance_controller
{


struct DCMState
{


    Eigen::Vector2d com_position;


    Eigen::Vector2d com_velocity;


    Eigen::Vector2d dcm_position;



    double omega0;



    bool valid;



    DCMState()
    :

    com_position(
        Eigen::Vector2d::Zero()
    ),

    com_velocity(
        Eigen::Vector2d::Zero()
    ),

    dcm_position(
        Eigen::Vector2d::Zero()
    ),

    omega0(0.0),

    valid(false)

    {}

};


}


#endif
