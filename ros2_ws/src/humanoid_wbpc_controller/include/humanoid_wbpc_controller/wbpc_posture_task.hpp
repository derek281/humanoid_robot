#ifndef HUMANOID_WBPC_POSTURE_TASK_HPP_
#define HUMANOID_WBPC_POSTURE_TASK_HPP_

#include <vector>


namespace humanoid_wbpc_controller
{


class WbpcPostureTask
{

public:

  WbpcPostureTask();


  void set_reference(
    const std::vector<double> & reference);


  std::vector<double>
  compute_error(
    const std::vector<double> & current);


private:

  std::vector<double>
  reference_position_;

};


}


#endif
