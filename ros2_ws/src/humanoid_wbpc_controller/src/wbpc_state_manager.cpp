#include "humanoid_wbpc_controller/wbpc_state_manager.hpp"

#include <cmath>


namespace humanoid_wbpc_controller
{


WbpcStateManager::WbpcStateManager()
{

  command_joint_names_ =
  {
    "left_hip_yaw_joint",
    "left_hip_roll_joint",
    "left_hip_pitch_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",

    "right_hip_yaw_joint",
    "right_hip_roll_joint",
    "right_hip_pitch_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",

    "waist_yaw_joint",

    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_elbow_joint",

    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_elbow_joint",

    "neck_yaw_joint",
    "neck_pitch_joint",

    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint"
  };

}


bool WbpcStateManager::update_joint_state(
  const sensor_msgs::msg::JointState & msg)
{

  joint_positions_.clear();
  joint_velocities_.clear();


  for(size_t i = 0; i < msg.name.size(); i++)
  {

    if(i < msg.position.size())
    {
      joint_positions_[msg.name[i]]
        = msg.position[i];
    }


    if(i < msg.velocity.size())
    {
      joint_velocities_[msg.name[i]]
        = msg.velocity[i];
    }

  }


  valid_state_ = validate_state();


  return valid_state_;

}


bool WbpcStateManager::validate_state()
{

  for(const auto & name : command_joint_names_)
  {

    if(joint_positions_.find(name)
       == joint_positions_.end())
    {
      return false;
    }


    if(!std::isfinite(
      joint_positions_[name]))
    {
      return false;
    }

  }


  return true;

}


bool WbpcStateManager::is_valid() const
{
  return valid_state_;
}


std::vector<double>
WbpcStateManager::get_command_positions() const
{

  std::vector<double> output;


  for(const auto & name : command_joint_names_)
  {
    output.push_back(
      joint_positions_.at(name));
  }


  return output;

}


std::vector<double>
WbpcStateManager::get_command_velocities() const
{

  std::vector<double> output;


  for(const auto & name : command_joint_names_)
  {

    auto it =
      joint_velocities_.find(name);


    if(it != joint_velocities_.end())
    {
      output.push_back(it->second);
    }
    else
    {
      output.push_back(0.0);
    }

  }


  return output;

}


}  // namespace humanoid_wbpc_controller
