#ifndef HUMANOID_BALANCE_CONTROLLER_DCM_MODEL_HPP_
#define HUMANOID_BALANCE_CONTROLLER_DCM_MODEL_HPP_


#include "dcm_state.hpp"



namespace humanoid_balance_controller
{


class DCMModel
{


public:


    DCMModel();



    void update(
        DCMState &state
    );


};



}


#endif
