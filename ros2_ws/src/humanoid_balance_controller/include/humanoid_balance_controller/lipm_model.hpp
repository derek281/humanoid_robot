#ifndef HUMANOID_BALANCE_CONTROLLER_LIPM_MODEL_HPP_
#define HUMANOID_BALANCE_CONTROLLER_LIPM_MODEL_HPP_


#include "lipm_state.hpp"



namespace humanoid_balance_controller
{


class LIPMModel
{


public:


    LIPMModel();



    void update(
        LIPMState &state
    );



private:


    double gravity_;

};


}


#endif
