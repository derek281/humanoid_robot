#include <rclcpp/rclcpp.hpp>


#include <humanoid_control_msgs/msg/contact_state.hpp>


#include "humanoid_balance_controller/support_state.hpp"



class SupportEstimatorNode :
public rclcpp::Node
{

public:


SupportEstimatorNode()
:
Node(
"support_estimator_node"
)
{


sub_ =
create_subscription
<humanoid_control_msgs::msg::ContactState>
(
"/humanoid/state/contact",
10,

std::bind(
&SupportEstimatorNode::callback,
this,
std::placeholders::_1
)

);


}



private:


void callback(
const humanoid_control_msgs::msg::ContactState::SharedPtr msg
)
{

(void)msg;


/*
 Contact message mapping
 will be connected after
 verifying exact message fields.
*/


RCLCPP_INFO_THROTTLE(
get_logger(),
*get_clock(),
5000,

"Support state received"
);


}



rclcpp::Subscription
<humanoid_control_msgs::msg::ContactState>::SharedPtr
sub_;


};



int main(
int argc,
char **argv
)
{

rclcpp::init(argc,argv);


auto node =
std::make_shared
<SupportEstimatorNode>();


rclcpp::spin(node);


rclcpp::shutdown();


return 0;

}
