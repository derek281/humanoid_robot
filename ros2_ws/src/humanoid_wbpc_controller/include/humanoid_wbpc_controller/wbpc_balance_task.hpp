#ifndef HUMANOID_WBPC_BALANCE_TASK_HPP_
#define HUMANOID_WBPC_BALANCE_TASK_HPP_

#include <vector>


namespace humanoid_wbpc_controller
{


class WbpcBalanceTask
{

public:

  WbpcBalanceTask();


  void set_com_reference(
    const std::vector<double> & reference);


  void set_com_current(
    const std::vector<double> & current);


  std::vector<double>
  compute_com_error();


  void set_pelvis_reference(
    const std::vector<double> & reference);


private:

  std::vector<double>
  com_reference_;


  std::vector<double>
  com_current_;


  std::vector<double>
  pelvis_reference_;

};


}


#endif
