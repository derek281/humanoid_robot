#ifndef HUMANOID_WBPC_JOINT_STATE_ADAPTER_HPP_
#define HUMANOID_WBPC_JOINT_STATE_ADAPTER_HPP_

#include <string>
#include <vector>
#include <unordered_map>


#include "sensor_msgs/msg/joint_state.hpp"


namespace humanoid_wbpc_controller
{

class WbpcJointStateAdapter
{

public:

  WbpcJointStateAdapter();


  bool convert(
    const sensor_msgs::msg::JointState & input,
    std::vector<double> & position,
    std::vector<double> & velocity);


private:

  std::vector<std::string> command_joint_names_;

};

}

#endif
