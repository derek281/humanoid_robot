#ifndef HUMANOID_BALANCE_CONTROLLER_DCM_ERROR_STATE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_DCM_ERROR_STATE_HPP_


#include <Eigen/Core>


namespace humanoid_balance_controller
{


struct DCMErrorState
{


    Eigen::Vector2d actual_dcm;


    Eigen::Vector2d reference_dcm;


    Eigen::Vector2d error;


    double magnitude;


    bool valid;



    DCMErrorState()
    :

    actual_dcm(
        Eigen::Vector2d::Zero()
    ),

    reference_dcm(
        Eigen::Vector2d::Zero()
    ),

    error(
        Eigen::Vector2d::Zero()
    ),

    magnitude(0.0),

    valid(false)

    {}

};


}


#endif
