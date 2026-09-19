#include "humanoid_wbpc_controller/wbpc_posture_task.hpp"

#include <cstddef>


namespace humanoid_wbpc_controller
{


WbpcPostureTask::WbpcPostureTask()
{

  reference_position_.resize(
    23,
    0.0);

}



void WbpcPostureTask::set_reference(
  const std::vector<double> & reference)
{

  if(reference.size() == 23)
  {
    reference_position_ = reference;
  }

}



std::vector<double>
WbpcPostureTask::compute_error(
  const std::vector<double> & current)
{

  std::vector<double> error;


  if(current.size() != 23)
  {
    return error;
  }


  error.resize(23);


  for(std::size_t i = 0; i < 23; i++)
  {
    error[i] =
      reference_position_[i]
      -
      current[i];
  }


  return error;

}


}
