#include "humanoid_wbpc_controller/wbpc_joint_state_adapter.hpp"


#include <cmath>


namespace humanoid_wbpc_controller
{


WbpcJointStateAdapter::WbpcJointStateAdapter()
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
    "left_shoulder_yaw_joint",
    "left_elbow_joint",

    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    "neck_yaw_joint",
    "neck_pitch_joint"
  };

}


bool WbpcJointStateAdapter::convert(
  const sensor_msgs::msg::JointState & input,
  std::vector<double> & position,
  std::vector<double> & velocity)
{


  if(
    input.name.size() != input.position.size()
  )
  {
    return false;
  }


  std::unordered_map<std::string,double> position_map;


  std::unordered_map<std::string,double> velocity_map;


  for(
    size_t i = 0;
    i < input.name.size();
    i++)
  {

    if(!std::isfinite(input.position[i]))
    {
      return false;
    }


    position_map[input.name[i]]
      = input.position[i];


    if(i < input.velocity.size())
    {

      if(!std::isfinite(input.velocity[i]))
      {
        return false;
      }

      velocity_map[input.name[i]]
        = input.velocity[i];
    }
    else
    {
      velocity_map[input.name[i]]
        = 0.0;
    }

  }



  position.clear();
  velocity.clear();


  for(
    const auto & name:
    command_joint_names_)
  {

    if(
      position_map.find(name)
      ==
      position_map.end()
    )
    {
      return false;
    }


    position.push_back(
      position_map[name]);


    velocity.push_back(
      velocity_map[name]);

  }


  if(position.size()!=23)
  {
    return false;
  }


  return true;

}


}
