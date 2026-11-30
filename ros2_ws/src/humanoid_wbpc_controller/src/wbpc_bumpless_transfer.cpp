#include "humanoid_wbpc_controller/wbpc_bumpless_transfer.hpp"


#include <cstddef>
#include <cmath>


namespace humanoid_wbpc_controller
{


WbpcBumplessTransfer::WbpcBumplessTransfer()
:
initialized_(false)
{

  reference_position_.resize(
    23,
    0.0);

}



bool WbpcBumplessTransfer::initialize(
  const std::vector<double>& current_position)
{


  if(current_position.size() != 23)
  {
    return false;
  }


  for(std::size_t i = 0; i < 23; i++)
  {

    if(!std::isfinite(current_position[i]))
    {
      return false;
    }

  }


  reference_position_ =
    current_position;


  initialized_ = true;


  return true;

}



bool WbpcBumplessTransfer::initialized() const
{

  return initialized_;

}



std::vector<double>
WbpcBumplessTransfer::reference() const
{

  return reference_position_;

}


}
