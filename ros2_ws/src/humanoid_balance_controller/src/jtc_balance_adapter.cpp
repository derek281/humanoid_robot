#include "humanoid_balance_controller/jtc_balance_adapter.hpp"



namespace humanoid_balance_controller
{


JTCBalanceAdapter::JTCBalanceAdapter()
{

}



trajectory_msgs::msg::JointTrajectory
JTCBalanceAdapter::create_command(
    const StandingBalanceReference &reference
)
{


    trajectory_msgs::msg::JointTrajectory msg;


    msg.points.resize(1);


    msg.points[0].positions =
        reference.joint_position;


    msg.points[0].velocities =
        reference.joint_velocity;



    return msg;

}



}
