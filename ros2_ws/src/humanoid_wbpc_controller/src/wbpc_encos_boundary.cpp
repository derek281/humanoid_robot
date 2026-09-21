#include "humanoid_wbpc_controller/wbpc_encos_boundary.hpp"


namespace humanoid_wbpc_controller
{


WbpcEncosBoundary::WbpcEncosBoundary()
:
command_allowed_(false)
{

}



bool WbpcEncosBoundary::command_allowed() const
{

  return command_allowed_;

}



void WbpcEncosBoundary::update_authorization(
  bool allowed)
{

  command_allowed_ = allowed;

}



std::string WbpcEncosBoundary::state() const
{

  if(command_allowed_)
  {
    return "ENCOS_COMMAND_AUTHORIZED";
  }
  else
  {
    return "ENCOS_COMMAND_BLOCKED";
  }

}


}
