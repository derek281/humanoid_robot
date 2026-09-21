#ifndef HUMANOID_WBPC_SAFETY_INTERFACE_HPP_
#define HUMANOID_WBPC_SAFETY_INTERFACE_HPP_

#include <string>


namespace humanoid_wbpc_controller
{


class WbpcSafetyInterface
{

public:

  WbpcSafetyInterface();


  bool joint_limit_ok() const;


  void update_joint_limit_status(
    bool status);


  std::string status() const;


private:

  bool joint_limit_ok_;

};


}

#endif
