#ifndef HUMANOID_BALANCE_CONTROLLER_BALANCE_DIAGNOSTIC_STATE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_BALANCE_DIAGNOSTIC_STATE_HPP_


#include <string>


namespace humanoid_balance_controller
{


struct BalanceDiagnosticState
{

    std::string mode;


    bool com_valid;


    bool dcm_valid;


    std::string support_mode;


    std::string controller_state;



    BalanceDiagnosticState()
    :

    mode("STANDING"),

    com_valid(false),

    dcm_valid(false),

    support_mode("UNKNOWN"),

    controller_state("INIT")

    {}

};


}


#endif
