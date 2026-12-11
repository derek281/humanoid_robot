from setuptools import setup

package_name = "humanoid_perception"

setup(
    name=package_name,
    version="0.0.1",
    packages=[package_name],
    data_files=[
        (
            "share/ament_index/resource_index/packages",
            ["resource/" + package_name],
        ),
        (
            "share/" + package_name,
            ["package.xml"],
        ),
        (
            "share/" + package_name + "/models",
            [
                "offline_pkg/05_MODELS/yolov8n.pt",
                "offline_pkg/05_MODELS/yolov8n-seg.pt",
            ],
        ),
        (
            "share/" + package_name + "/launch",
            [
                "launch/image_debug.launch.py",
                "launch/fake_camera.launch.py",
                "launch/fake_camera_debug.launch.py",
                "launch/object_detection.launch.py",
                "launch/fake_camera_object_detection.launch.py",
                "launch/face_detector.launch.py",
                "launch/face_perception.launch.py",
            ],
        ),
        (
            "share/" + package_name + "/config",
            [
                "config/image_debug.yaml",
                "config/fake_camera.yaml",
                "config/object_detection.yaml",
                "config/face_detector.yaml",
                "config/face_recognition.yaml",
            ],
        ),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="robot_team",
    maintainer_email="robot_team@example.com",
    description="Humanoid robot perception package",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            
            'perception_fusion_node = humanoid_perception.perception_fusion_node:main',
'debug_image_saver_node = humanoid_perception.debug_image_saver_node:main',
            "fake_camera_node = humanoid_perception.fake_camera_node:main",
            'object_detection_node = humanoid_perception.object_detection_node:main',
            'depth_pose_estimation_node = humanoid_perception.depth_pose_estimation_node:main',
            'table_plane_detection_node = humanoid_perception.table_plane_detection_node:main',
            'object_relation_node = humanoid_perception.object_relation_node:main',
            'human_detection_node = humanoid_perception.human_detection_node:main',
            'scene_state_builder_node = humanoid_perception.scene_state_builder_node:main',
            'objects_json_saver_node = humanoid_perception.objects_json_saver_node:main',
            'yolo_segmentation_node = humanoid_perception.yolo_segmentation_node:main',
            "perception_runtime_manager_node = humanoid_perception.perception_runtime_manager_node:main",
            'save_segmentation_image_once = humanoid_perception.save_segmentation_image_once:main',
            'face_detector_node = humanoid_perception.face_detector_node:main',
            'face_recognition_node = humanoid_perception.face_recognition_node:main',

        ],
    },
)
