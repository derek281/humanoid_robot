#include "humanoid_balance_controller/balance_feedback_controller.hpp"


namespace humanoid_balance_controller
{


BalanceFeedbackController::BalanceFeedbackController()
:
gain_(1.0)
{

}



void BalanceFeedbackController::update(
    BalanceCorrectionState &state
)
{


    state.correction =

        -gain_

        *

        state.dcm_error;



    state.valid = true;


}



}
