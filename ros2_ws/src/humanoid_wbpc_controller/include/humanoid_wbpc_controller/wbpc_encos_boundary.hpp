#ifndef HUMANOID_WBPC_ENCOS_BOUNDARY_HPP_
#define HUMANOID_WBPC_ENCOS_BOUNDARY_HPP_


#include <string>


namespace humanoid_wbpc_controller
{


class WbpcEncosBoundary
{


public:


  WbpcEncosBoundary();


  bool command_allowed() const;


  void update_authorization(
    bool allowed);


  std::string state() const;


private:


  bool command_allowed_;


};


}


#endif
