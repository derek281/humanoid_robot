#include "humanoid_wbpc_controller/wbpc_balance_task.hpp"

#include <cstddef>


namespace humanoid_wbpc_controller
{


WbpcBalanceTask::WbpcBalanceTask()
{

  com_reference_.resize(
    3,
    0.0);


  com_current_.resize(
    3,
    0.0);


  pelvis_reference_.resize(
    3,
    0.0);

}



void WbpcBalanceTask::set_com_reference(
  const std::vector<double> & reference)
{

  if(reference.size() == 3)
  {
    com_reference_ = reference;
  }

}



void WbpcBalanceTask::set_com_current(
  const std::vector<double> & current)
{

  if(current.size() == 3)
  {
    com_current_ = current;
  }

}



std::vector<double>
WbpcBalanceTask::compute_com_error()
{

  std::vector<double> error;

  error.resize(
    3,
    0.0);


  for(std::size_t i = 0; i < 3; i++)
  {

    error[i] =
      com_reference_[i]
      -
      com_current_[i];

  }


  return error;

}



void WbpcBalanceTask::set_pelvis_reference(
  const std::vector<double> & reference)
{

  if(reference.size() == 3)
  {
    pelvis_reference_ = reference;
  }

}


}
