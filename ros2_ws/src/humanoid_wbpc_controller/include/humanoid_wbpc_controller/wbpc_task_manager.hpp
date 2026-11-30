#ifndef HUMANOID_WBPC_TASK_MANAGER_HPP_
#define HUMANOID_WBPC_TASK_MANAGER_HPP_

#include <string>
#include <vector>


namespace humanoid_wbpc_controller
{


struct WbpcTask
{

  std::string name;

  int priority;

  bool enabled;

};


class WbpcTaskManager
{

public:

  WbpcTaskManager();


  std::vector<WbpcTask>
  get_tasks() const;


  bool enable_task(
    const std::string & name);


  bool disable_task(
    const std::string & name);


private:

  std::vector<WbpcTask> tasks_;

};


}


#endif
