#include <rclcpp/rclcpp.hpp>

#include <geometry_msgs/msg/point.hpp>

#include <humanoid_control_msgs/msg/floating_base_state.hpp>


class COMEstimatorNode :
public rclcpp::Node
{

public:

    COMEstimatorNode()
    :
    Node("com_estimator_node")
    {


        pub_ =
        create_publisher
        <geometry_msgs::msg::Point>
        (
            "/humanoid/state/com",
            10
        );


        sub_ =
        create_subscription
        <humanoid_control_msgs::msg::FloatingBaseState>
        (
            "/humanoid/state/floating_base",
            10,

            std::bind(
                &COMEstimatorNode::callback,
                this,
                std::placeholders::_1
            )
        );


    }



private:


    void callback(
        const humanoid_control_msgs::msg::FloatingBaseState::SharedPtr msg
    )
    {


        (void)msg;


        geometry_msgs::msg::Point com;


        /*
         Initial standing COM model

         Later:
         URDF/MJCF mass model

        */


        com.x = 0.0;

        com.y = 0.0;

        com.z = 0.85;



        pub_->publish(com);


    }



    rclcpp::Publisher
    <geometry_msgs::msg::Point>::SharedPtr pub_;


    rclcpp::Subscription
    <humanoid_control_msgs::msg::FloatingBaseState>::SharedPtr sub_;


};



int main(
    int argc,
    char **argv
)
{

    rclcpp::init(argc,argv);


    auto node =
    std::make_shared<COMEstimatorNode>();


    rclcpp::spin(node);


    rclcpp::shutdown();


    return 0;

}
