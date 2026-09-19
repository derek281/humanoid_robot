#ifndef HUMANOID_WBPC_JTC_INTERFACE_HPP_
#define HUMANOID_WBPC_JTC_INTERFACE_HPP_

#include <string>
#include <vector>

#include "trajectory_msgs/msg/joint_trajectory.hpp"


namespace humanoid_wbpc_controller
{


class WbpcJtcInterface
{

public:

  WbpcJtcInterface();


  bool create_command(
    const std::vector<double> & position,
    const std::vector<double> & velocity,
    trajectory_msgs::msg::JointTrajectory & msg);


private:

  std::vector<std::string>
  joint_names_;

};


}


#endif
