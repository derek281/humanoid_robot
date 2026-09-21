#include "humanoid_wbpc_controller/wbpc_joint_limit_task.hpp"

#include <cstddef>


namespace humanoid_wbpc_controller
{


WbpcJointLimitTask::WbpcJointLimitTask()
{

  minimum_limits_.resize(
    23,
    -3.14);


  maximum_limits_.resize(
    23,
    3.14);

}



void WbpcJointLimitTask::set_limits(
  const std::vector<double> & minimum,
  const std::vector<double> & maximum)
{

  if(
    minimum.size() == 23 &&
    maximum.size() == 23)
  {
    minimum_limits_ = minimum;
    maximum_limits_ = maximum;
  }

}



bool WbpcJointLimitTask::check(
  const std::vector<double> & position) const
{

  if(position.size() != 23)
  {
    return false;
  }


  for(std::size_t i = 0; i < 23; i++)
  {

    if(position[i] < minimum_limits_[i])
    {
      return false;
    }


    if(position[i] > maximum_limits_[i])
    {
      return false;
    }

  }


  return true;

}


}
