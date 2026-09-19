#ifndef HUMANOID_WBPC_BUMPLESS_TRANSFER_HPP_
#define HUMANOID_WBPC_BUMPLESS_TRANSFER_HPP_


#include <vector>


namespace humanoid_wbpc_controller
{


class WbpcBumplessTransfer
{


public:


  WbpcBumplessTransfer();


  bool initialize(
    const std::vector<double>& current_position);


  bool initialized() const;


  std::vector<double> reference() const;


private:


  bool initialized_;


  std::vector<double> reference_position_;


};


}


#endif
