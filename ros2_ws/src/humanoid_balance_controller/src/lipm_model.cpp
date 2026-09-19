#include "humanoid_balance_controller/lipm_model.hpp"


#include <cmath>



namespace humanoid_balance_controller
{


LIPMModel::LIPMModel()
:
gravity_(9.81)
{

}



void LIPMModel::update(
    LIPMState &state
)
{


    state.omega0 =
        std::sqrt(
            gravity_
            /
            state.com_height
        );



    state.com_acceleration =

        state.omega0
        *
        state.omega0
        *
        (
            state.com_position
            -
            state.support_point
        );


}


}
