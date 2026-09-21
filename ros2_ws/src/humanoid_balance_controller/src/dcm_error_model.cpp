#include "humanoid_balance_controller/dcm_error_model.hpp"


#include <cmath>



namespace humanoid_balance_controller
{


DCMErrorModel::DCMErrorModel()
{

}



void DCMErrorModel::update(
    DCMErrorState &state
)
{


    state.error =

        state.actual_dcm

        -

        state.reference_dcm;



    state.magnitude =

        state.error.norm();



    state.valid = true;


}


}
