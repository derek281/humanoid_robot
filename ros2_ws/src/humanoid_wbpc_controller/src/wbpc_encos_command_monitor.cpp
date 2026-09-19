#include "humanoid_wbpc_controller/wbpc_encos_command_monitor.hpp"


namespace humanoid_wbpc_controller
{


WbpcEncosCommandMonitor::WbpcEncosCommandMonitor()
:
command_received_(false)
{

}



void WbpcEncosCommandMonitor::update_command_status(
  bool received)
{

  command_received_ = received;

}



bool WbpcEncosCommandMonitor::command_received() const
{

  return command_received_;

}



std::string WbpcEncosCommandMonitor::status() const
{

  if(command_received_)
  {
    return "ENCOS_COMMAND_PATH_ACTIVE";
  }
  else
  {
    return "ENCOS_COMMAND_PATH_IDLE";
  }

}


}
