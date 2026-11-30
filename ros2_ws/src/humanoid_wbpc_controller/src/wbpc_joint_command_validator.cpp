#include "humanoid_wbpc_controller/wbpc_joint_command_validator.hpp"

#include <cmath>


namespace humanoid_wbpc_controller
{


WbpcJointCommandValidator::WbpcJointCommandValidator()
:
status_("INIT")
{

  expected_joint_names_ =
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


bool WbpcJointCommandValidator::validate(
  const std::vector<std::string>& joint_names,
  const std::vector<double>& positions,
  const std::vector<double>& velocities)
{

  if(joint_names.size()!=23)
  {
    status_="FAIL_JOINT_COUNT";
    return false;
  }


  if(positions.size()!=23)
  {
    status_="FAIL_POSITION_COUNT";
    return false;
  }


  if(velocities.size()!=23)
  {
    status_="FAIL_VELOCITY_COUNT";
    return false;
  }


  for(std::size_t i=0;i<23;i++)
  {

    if(joint_names[i]!=expected_joint_names_[i])
    {
      status_="FAIL_JOINT_ORDER";
      return false;
    }


    if(!std::isfinite(positions[i]))
    {
      status_="FAIL_POSITION_NAN_INF";
      return false;
    }


    if(!std::isfinite(velocities[i]))
    {
      status_="FAIL_VELOCITY_NAN_INF";
      return false;
    }

  }


  status_="PASS";

  return true;

}



std::string WbpcJointCommandValidator::status() const
{
  return status_;
}


}
