#include "humanoid_balance_controller/dcm_model.hpp"



namespace humanoid_balance_controller
{


DCMModel::DCMModel()
{

}



void DCMModel::update(
    DCMState &state
)
{


    if(state.omega0 <= 0.0)
    {

        state.valid=false;

        return;

    }



    state.dcm_position =

        state.com_position

        +

        (
            state.com_velocity
            /
            state.omega0
        );



    state.valid=true;


}



}
