#ifndef HUMANOID_WBPC_NULL_SPACE_HPP_
#define HUMANOID_WBPC_NULL_SPACE_HPP_

#include <vector>


namespace humanoid_wbpc_controller
{


class WbpcNullSpace
{

public:

  WbpcNullSpace();


  void set_reference(
    const std::vector<double> & reference);


  std::vector<double>
  compute_error(
    const std::vector<double> & current);


  void set_enabled(
    bool enabled);


  bool is_enabled() const;


private:

  std::vector<double>
  reference_position_;


  bool enabled_{true};

};


}


#endif
