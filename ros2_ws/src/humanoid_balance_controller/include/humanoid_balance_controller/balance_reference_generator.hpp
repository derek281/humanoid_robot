#ifndef HUMANOID_BALANCE_CONTROLLER_BALANCE_REFERENCE_GENERATOR_HPP_
#define HUMANOID_BALANCE_CONTROLLER_BALANCE_REFERENCE_GENERATOR_HPP_


#include "balance_reference_state.hpp"

#include "balance_correction_state.hpp"



namespace humanoid_balance_controller
{


class BalanceReferenceGenerator
{


public:


    BalanceReferenceGenerator();



    void update(
        const BalanceCorrectionState &correction,
        BalanceReferenceState &reference
    );


private:


    double position_gain_;


};


}


#endif
