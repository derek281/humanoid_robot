#ifndef HUMANOID_BALANCE_CONTROLLER_BALANCE_REFERENCE_STATE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_BALANCE_REFERENCE_STATE_HPP_


#include <Eigen/Core>


namespace humanoid_balance_controller
{


struct BalanceReferenceState
{


    Eigen::Vector3d pelvis_position_offset;


    double roll_offset;


    double pitch_offset;


    bool valid;



    BalanceReferenceState()
    :

    pelvis_position_offset(
        Eigen::Vector3d::Zero()
    ),

    roll_offset(0.0),

    pitch_offset(0.0),

    valid(false)

    {}

};


}


#endif
