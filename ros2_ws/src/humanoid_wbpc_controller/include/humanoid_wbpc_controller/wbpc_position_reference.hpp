#ifndef HUMANOID_WBPC_POSITION_REFERENCE_HPP_
#define HUMANOID_WBPC_POSITION_REFERENCE_HPP_

#include <vector>


namespace humanoid_wbpc_controller
{


class WbpcPositionReference
{

public:

  WbpcPositionReference();


  bool set_position(
    const std::vector<double> & position);


  bool set_velocity(
    const std::vector<double> & velocity);


  std::vector<double>
  position() const;


  std::vector<double>
  velocity() const;


private:

  std::vector<double>
  position_reference_;


  std::vector<double>
  velocity_reference_;

};


}


#endif
