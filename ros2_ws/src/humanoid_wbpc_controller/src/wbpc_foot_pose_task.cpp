#include "humanoid_wbpc_controller/wbpc_foot_pose_task.hpp"

#include <cstddef>


namespace humanoid_wbpc_controller
{


WbpcFootPoseTask::WbpcFootPoseTask()
{

  left_reference_.resize(
    6,
    0.0);


  right_reference_.resize(
    6,
    0.0);

}



void WbpcFootPoseTask::set_left_reference(
  const std::vector<double> & pose)
{

  if(pose.size() == 6)
  {
    left_reference_ = pose;
  }

}



void WbpcFootPoseTask::set_right_reference(
  const std::vector<double> & pose)
{

  if(pose.size() == 6)
  {
    right_reference_ = pose;
  }

}



std::vector<double>
WbpcFootPoseTask::left_error(
  const std::vector<double> & current)
{

  std::vector<double> error;


  if(current.size() != 6)
  {
    return error;
  }


  error.resize(6);


  for(std::size_t i = 0; i < 6; i++)
  {
    error[i] =
      left_reference_[i]
      -
      current[i];
  }


  return error;

}



std::vector<double>
WbpcFootPoseTask::right_error(
  const std::vector<double> & current)
{

  std::vector<double> error;


  if(current.size() != 6)
  {
    return error;
  }


  error.resize(6);


  for(std::size_t i = 0; i < 6; i++)
  {
    error[i] =
      right_reference_[i]
      -
      current[i];
  }


  return error;

}


}
