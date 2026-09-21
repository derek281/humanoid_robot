#ifndef HUMANOID_BALANCE_CONTROLLER_BALANCE_FEEDBACK_CONTROLLER_HPP_
#define HUMANOID_BALANCE_CONTROLLER_BALANCE_FEEDBACK_CONTROLLER_HPP_


#include "balance_correction_state.hpp"


namespace humanoid_balance_controller
{


class BalanceFeedbackController
{


public:


    BalanceFeedbackController();



    void update(
        BalanceCorrectionState &state
    );


private:


    double gain_;


};


}


#endif
