from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def test_driver_profile_contract():
    cfg = yaml.safe_load(
        (ROOT / 'config' / 'realsense_driver.yaml').read_text()
    )

    assert cfg['enable_color'] is True
    assert cfg['enable_depth'] is True

    assert cfg['rgb_camera.color_profile'] == '1280x720x30'
    assert cfg['depth_module.depth_profile'] == '848x480x30'

    assert cfg['rgb_camera.color_format'] == 'RGB8'
    assert cfg['depth_module.depth_format'] == 'Z16'

    assert cfg['enable_sync'] is True
    assert cfg['align_depth.enable'] is True

    assert cfg['publish_tf'] is True
    assert float(cfg['tf_publish_rate']) == 0.0


def test_canonical_remaps_are_frozen():
    launch_text = (
        ROOT / 'launch' / 'layer02_03_realsense.launch.py'
    ).read_text()

    assert '/camera/depth/image_rect_raw' in launch_text
    assert '/camera/depth/image_raw' in launch_text

    assert '/camera/depth/color/points' in launch_text
    assert '/camera/depth/points' in launch_text


def test_supervisor_requires_rgb_depth_alignment():
    cfg = yaml.safe_load(
        (ROOT / 'config' / 'realsense_supervisor.yaml').read_text()
    )

    params = cfg['realsense_supervisor_node']['ros__parameters']

    assert params['require_aligned_depth'] is True
    assert params['require_pointcloud'] is False
    assert params['require_imu'] is False

    assert params['expected_depth_encoding'] == '16UC1'


def test_runtime_switches_are_not_duplicated_in_driver_yaml():
    cfg = yaml.safe_load(
        (ROOT / 'config' / 'realsense_driver.yaml').read_text()
    )

    launch_owned = (
        'pointcloud.enable',
        'enable_gyro',
        'enable_accel',
        'unite_imu_method',
        'initial_reset',
    )

    for key in launch_owned:
        assert key not in cfg


def test_base_launch_supports_realsense_playback():
    launch_text = (
        ROOT / 'launch' / 'layer02_03_realsense.launch.py'
    ).read_text()

    assert "LaunchConfiguration('rosbag_filename')" in launch_text
    assert "LaunchConfiguration('rosbag_loop')" in launch_text

    assert "'rosbag_filename': rosbag_filename" in launch_text
    assert "'rosbag_loop': rosbag_loop" in launch_text


def test_acceptance_launch_forwards_playback():
    launch_text = (
        ROOT /
        'launch' /
        'layer02_03_realsense_acceptance.launch.py'
    ).read_text()

    assert "'rosbag_filename': rosbag_filename" in launch_text
    assert "'rosbag_loop': rosbag_loop" in launch_text

    assert "'driver_config': driver_config" in launch_text
    assert "'supervisor_config': supervisor_config" in launch_text


def test_playback_profile_is_not_locked_to_physical_hardware():
    cfg = yaml.safe_load(
        (ROOT / 'config' / 'realsense_playback.yaml').read_text()
    )

    forbidden = (
        'rgb_camera.color_profile',
        'depth_module.depth_profile',
        'rgb_camera.enable_auto_exposure',
        'depth_module.enable_auto_exposure',
        'depth_module.emitter_enabled',
        'pointcloud.enable',
        'enable_gyro',
        'enable_accel',
        'unite_imu_method',
        'initial_reset',
    )

    for key in forbidden:
        assert key not in cfg

    assert cfg['enable_color'] is True
    assert cfg['enable_depth'] is True
    assert cfg['enable_sync'] is True
    assert cfg['align_depth.enable'] is True
    assert cfg['publish_tf'] is True


def test_playback_supervisor_does_not_force_recording_dimensions():
    cfg = yaml.safe_load(
        (
            ROOT /
            'config' /
            'realsense_supervisor_playback.yaml'
        ).read_text()
    )

    params = cfg['realsense_supervisor_node']['ros__parameters']

    assert params['expected_color_width'] == 0
    assert params['expected_color_height'] == 0
    assert params['expected_color_rate_hz'] == 0.0

    assert params['expected_depth_width'] == 0
    assert params['expected_depth_height'] == 0
    assert params['expected_depth_rate_hz'] == 0.0

    assert params['require_aligned_depth'] is True
    assert params['require_imu'] is False
