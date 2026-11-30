#ifndef HUMANOID_BALANCE_CONTROLLER_STANDING_BALANCE_REFERENCE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_STANDING_BALANCE_REFERENCE_HPP_


#include <vector>


namespace humanoid_balance_controller
{


struct StandingBalanceReference
{


    std::vector<double> joint_position;


    std::vector<double> joint_velocity;


    bool valid;



    StandingBalanceReference()
    :
    joint_position(23,0.0),

    joint_velocity(23,0.0),

    valid(false)

    {}

};


}


#endif
