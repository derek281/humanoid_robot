#ifndef HUMANOID_WBPC_COM_TASK_HPP_
#define HUMANOID_WBPC_COM_TASK_HPP_

#include <vector>


namespace humanoid_wbpc_controller
{


class WbpcComTask
{

public:

  WbpcComTask();


  void set_reference(
    const std::vector<double> & reference);


  void set_current(
    const std::vector<double> & current);


  std::vector<double>
  compute_error();


private:

  std::vector<double>
  reference_com_;


  std::vector<double>
  current_com_;

};


}


#endif
