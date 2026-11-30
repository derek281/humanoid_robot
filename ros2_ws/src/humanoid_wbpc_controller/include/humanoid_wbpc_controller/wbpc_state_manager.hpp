#ifndef HUMANOID_WBPC_STATE_MANAGER_HPP_
#define HUMANOID_WBPC_STATE_MANAGER_HPP_

#include <string>
#include <vector>
#include <unordered_map>

#include "sensor_msgs/msg/joint_state.hpp"


namespace humanoid_wbpc_controller
{

class WbpcStateManager
{

public:

  WbpcStateManager();


  bool update_joint_state(
    const sensor_msgs::msg::JointState & msg);


  bool is_valid() const;


  std::vector<double>
  get_command_positions() const;


  std::vector<double>
  get_command_velocities() const;


private:

  bool validate_state();


  std::vector<std::string> command_joint_names_;


  std::unordered_map<std::string, double>
  joint_positions_;


  std::unordered_map<std::string, double>
  joint_velocities_;


  bool valid_state_{false};

};


}  // namespace humanoid_wbpc_controller


#endif
