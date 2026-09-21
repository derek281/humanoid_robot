#include "humanoid_wbpc_controller/wbpc_com_task.hpp"

#include <cstddef>


namespace humanoid_wbpc_controller
{


WbpcComTask::WbpcComTask()
{

  reference_com_.resize(
    3,
    0.0);


  current_com_.resize(
    3,
    0.0);

}



void WbpcComTask::set_reference(
  const std::vector<double> & reference)
{

  if(reference.size() == 3)
  {
    reference_com_ = reference;
  }

}



void WbpcComTask::set_current(
  const std::vector<double> & current)
{

  if(current.size() == 3)
  {
    current_com_ = current;
  }

}



std::vector<double>
WbpcComTask::compute_error()
{

  std::vector<double> error;


  error.resize(
    3,
    0.0);


  for(std::size_t i = 0; i < 3; i++)
  {

    error[i] =
      reference_com_[i]
      -
      current_com_[i];

  }


  return error;

}


}
