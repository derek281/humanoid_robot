#include "humanoid_wbpc_controller/wbpc_position_reference.hpp"

#include <cmath>


namespace humanoid_wbpc_controller
{


WbpcPositionReference::WbpcPositionReference()
{

  position_reference_.resize(
    23,
    0.0);


  velocity_reference_.resize(
    23,
    0.0);

}



bool WbpcPositionReference::set_position(
  const std::vector<double> & position)
{

  if(position.size() != 23)
  {
    return false;
  }


  for(double value : position)
  {

    if(!std::isfinite(value))
    {
      return false;
    }

  }


  position_reference_ = position;

  return true;

}



bool WbpcPositionReference::set_velocity(
  const std::vector<double> & velocity)
{

  if(velocity.size() != 23)
  {
    return false;
  }


  for(double value : velocity)
  {

    if(!std::isfinite(value))
    {
      return false;
    }

  }


  velocity_reference_ = velocity;

  return true;

}



std::vector<double>
WbpcPositionReference::position() const
{

  return position_reference_;

}



std::vector<double>
WbpcPositionReference::velocity() const
{

  return velocity_reference_;

}


}
