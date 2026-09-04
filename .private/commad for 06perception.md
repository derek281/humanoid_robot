ros2 run image_view image_view \
  --ros-args \
  -r image:=/camera/camera/color/image_raw \
  -p image_transport:=raw