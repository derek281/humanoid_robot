"""Dashboard ROS 2 subscription framework.

Dashboard 02-44.

All topics in this section are virtual WSL2 development topics.
No physical robot transport is used.
"""

from __future__ import annotations

import json
import time

from std_msgs.msg import String


class DashboardTopicSubscriptionManager:

    TOPICS = {
        "nanopc":
            "/dashboard_bridge/virtual/nanopc/status",

        "jetson":
            "/dashboard_bridge/virtual/jetson/status",

        "perception":
            "/dashboard_bridge/virtual/perception/status",
    }


    def __init__(
        self,
        node,
    ):

        self._node=node

        self._subscriptions=[]

        self._records={

            key:{
                "count":0,
                "last_monotonic":None,
                "last_payload":None,
                "parse_errors":0,
            }

            for key
            in self.TOPICS
        }


        for key,topic in self.TOPICS.items():

            subscription=(
                node.create_subscription(
                    String,
                    topic,
                    self._make_callback(
                        key
                    ),
                    10,
                )
            )

            self._subscriptions.append(
                subscription
            )


        node.get_logger().info(
            "Virtual ROS topic subscriptions enabled"
        )


        for key,topic in self.TOPICS.items():

            node.get_logger().info(
                f"subscription[{key}]={topic}"
            )


    def _make_callback(
        self,
        key,
    ):

        def callback(
            message,
        ):

            record=(
                self._records[
                    key
                ]
            )


            record[
                "count"
            ] += 1

            record[
                "last_monotonic"
            ]=time.monotonic()


            try:

                payload=json.loads(
                    message.data
                )

                record[
                    "last_payload"
                ]=payload


            except json.JSONDecodeError:

                record[
                    "parse_errors"
                ] += 1

                record[
                    "last_payload"
                ]={
                    "raw":
                        message.data
                }


            if record["count"]==1:

                self._node.get_logger().info(
                    f"first virtual {key} telemetry received"
                )


        return callback


    def status(
        self,
    ):

        now=time.monotonic()

        result={}


        for key,record in self._records.items():

            last=(
                record[
                    "last_monotonic"
                ]
            )


            result[key]={

                "topic":
                    self.TOPICS[
                        key
                    ],

                "count":
                    record[
                        "count"
                    ],

                "age_sec":
                    None
                    if last is None
                    else now-last,

                "parse_errors":
                    record[
                        "parse_errors"
                    ],

                "last_payload":
                    record[
                        "last_payload"
                    ],
            }


        return result
