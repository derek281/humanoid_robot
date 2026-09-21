#include <rclcpp/rclcpp.hpp>


#include <std_msgs/msg/string.hpp>


#include "humanoid_balance_controller/balance_diagnostic_state.hpp"



using namespace humanoid_balance_controller;



class BalanceDiagnosticNode :
public rclcpp::Node
{

public:


BalanceDiagnosticNode()
:
Node(
"balance_diagnostic_node"
)
{


    publisher_ =
    create_publisher
    <std_msgs::msg::String>
    (
        "/humanoid/control/balance/status",
        10
    );



    timer_ =
    create_wall_timer(
        std::chrono::milliseconds(100),

        std::bind(
            &BalanceDiagnosticNode::publish_status,
            this
        )
    );


}



private:


void publish_status()
{

    std_msgs::msg::String msg;


    msg.data =
        "{"
        "\"mode\":\""
        + state_.mode
        +
        "\",\"com_valid\":"
        +
        (state_.com_valid ? "true":"false")
        +
        ",\"dcm_valid\":"
        +
        (state_.dcm_valid ? "true":"false")
        +
        ",\"support\":\""
        +
        state_.support_mode
        +
        "\",\"state\":\""
        +
        state_.controller_state
        +
        "\"}";



    publisher_->publish(msg);

}



BalanceDiagnosticState state_;



rclcpp::Publisher
<std_msgs::msg::String>::SharedPtr
publisher_;


rclcpp::TimerBase::SharedPtr timer_;


};



int main(
int argc,
char **argv
)
{

rclcpp::init(argc,argv);


auto node =
std::make_shared<BalanceDiagnosticNode>();


rclcpp::spin(node);


rclcpp::shutdown();


return 0;

}
