#include "humanoid_balance_controller/balance_reference_generator.hpp"



namespace humanoid_balance_controller
{


BalanceReferenceGenerator::BalanceReferenceGenerator()
:
position_gain_(0.01)
{

}



void BalanceReferenceGenerator::update(
    const BalanceCorrectionState &correction,
    BalanceReferenceState &reference
)
{


    reference.pelvis_position_offset.x()
        =
        position_gain_
        *
        correction.correction.x();



    reference.pelvis_position_offset.y()
        =
        position_gain_
        *
        correction.correction.y();



    reference.roll_offset = 0.0;


    reference.pitch_offset = 0.0;



    reference.valid = true;


}


}
