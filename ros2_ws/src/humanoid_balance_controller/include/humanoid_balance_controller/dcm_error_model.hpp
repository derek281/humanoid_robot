#ifndef HUMANOID_BALANCE_CONTROLLER_DCM_ERROR_MODEL_HPP_
#define HUMANOID_BALANCE_CONTROLLER_DCM_ERROR_MODEL_HPP_


#include "dcm_error_state.hpp"


namespace humanoid_balance_controller
{


class DCMErrorModel
{


public:


    DCMErrorModel();


    void update(
        DCMErrorState &state
    );


};


}


#endif
