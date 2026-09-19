#ifndef HUMANOID_BALANCE_CONTROLLER_JTC_BALANCE_ADAPTER_HPP_
#define HUMANOID_BALANCE_CONTROLLER_JTC_BALANCE_ADAPTER_HPP_


#include "standing_balance_reference.hpp"


#include <trajectory_msgs/msg/joint_trajectory.hpp>



namespace humanoid_balance_controller
{


class JTCBalanceAdapter
{


public:


    JTCBalanceAdapter();



    trajectory_msgs::msg::JointTrajectory create_command(
        const StandingBalanceReference &reference
    );


};


}


#endif
