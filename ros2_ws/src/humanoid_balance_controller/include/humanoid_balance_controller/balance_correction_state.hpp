#ifndef HUMANOID_BALANCE_CONTROLLER_BALANCE_CORRECTION_STATE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_BALANCE_CORRECTION_STATE_HPP_


#include <Eigen/Core>


namespace humanoid_balance_controller
{


struct BalanceCorrectionState
{


    Eigen::Vector2d correction;


    Eigen::Vector2d dcm_error;


    double gain;


    bool valid;



    BalanceCorrectionState()
    :

    correction(
        Eigen::Vector2d::Zero()
    ),

    dcm_error(
        Eigen::Vector2d::Zero()
    ),

    gain(1.0),

    valid(false)

    {}

};


}


#endif
