#ifndef HUMANOID_WBPC_ENCOS_COMMAND_MONITOR_HPP_
#define HUMANOID_WBPC_ENCOS_COMMAND_MONITOR_HPP_


#include <string>


namespace humanoid_wbpc_controller
{


class WbpcEncosCommandMonitor
{


public:


  WbpcEncosCommandMonitor();


  void update_command_status(
    bool received);


  bool command_received() const;


  std::string status() const;


private:


  bool command_received_;


};


}


#endif
