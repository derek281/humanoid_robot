#!/usr/bin/env python3


import rclpy

from rclpy.node import Node

from sensor_msgs.msg import Image

from cv_bridge import CvBridge



class OCRNode(Node):

    def __init__(self):

        super().__init__('ocr_node')


        self.bridge = CvBridge()


        self.image_received = False


        self.subscription = self.create_subscription(
            Image,
            '/camera/color/image_raw',
            self.image_callback,
            10
        )


        self.get_logger().info(
            "OCR node started"
        )

        self.get_logger().info(
            "Waiting for /camera/color/image_raw"
        )



    def image_callback(self, msg):

        try:

            image = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding='rgb8'
            )


            self.image_received = True


            self.get_logger().info(
                "Image received "
                f"{image.shape}"
            )


        except Exception as e:

            self.get_logger().error(
                f"Image conversion failed: {e}"
            )



def main(args=None):

    rclpy.init(args=args)

    node = OCRNode()


    try:

        rclpy.spin(node)


    except KeyboardInterrupt:

        pass


    node.destroy_node()


    if rclpy.ok():

        rclpy.shutdown()



if __name__ == '__main__':

    main()

