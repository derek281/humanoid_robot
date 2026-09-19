#include "humanoid_wbpc_controller/wbpc_safety_interface.hpp"


namespace humanoid_wbpc_controller
{


WbpcSafetyInterface::WbpcSafetyInterface()
:
joint_limit_ok_(true)
{

}



bool WbpcSafetyInterface::joint_limit_ok() const
{

  return joint_limit_ok_;

}



void WbpcSafetyInterface::update_joint_limit_status(
  bool status)
{

  joint_limit_ok_ = status;

}



std::string WbpcSafetyInterface::status() const
{

  if(joint_limit_ok_)
  {
    return "AUTHORIZED";
  }
  else
  {
    return "BLOCKED_JOINT_LIMIT";
  }

}


}
