#ifndef HUMANOID_BALANCE_CONTROLLER_SUPPORT_STATE_HPP_
#define HUMANOID_BALANCE_CONTROLLER_SUPPORT_STATE_HPP_


namespace humanoid_balance_controller
{


enum class SupportMode
{

    UNKNOWN = 0,

    DOUBLE_SUPPORT,

    LEFT_SUPPORT,

    RIGHT_SUPPORT,

    NO_SUPPORT

};



struct SupportState
{

    bool left_contact;

    bool right_contact;


    SupportMode mode;


    bool valid;



    SupportState()
    :
    left_contact(false),

    right_contact(false),

    mode(SupportMode::UNKNOWN),

    valid(false)

    {}

};


}


#endif
