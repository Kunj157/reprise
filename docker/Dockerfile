# The base is fixed by digest. The ROS packages are not: their server keeps only the newest versions.
# So the proof will use the finished image from the registry, by its own digest.
FROM ros:jazzy-ros-base@sha256:72ddfbf080e5aa3f12270626523dbfd8f38a2becb494ef19d40850196bf33adb

RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    libgl1-mesa-dri \
    ros-jazzy-nav2-bringup \
    ros-jazzy-nav2-minimal-tb3-sim \
    ros-jazzy-rosbag2-storage-mcap \
    ros-jazzy-scenario-execution-gazebo \
    ros-jazzy-scenario-execution-nav2 \
    ros-jazzy-scenario-execution-ros \
    ros-jazzy-slam-toolbox \
  && rm -rf /var/lib/apt/lists/*

# No graphics card is necessary: Mesa draws the laser scan on the processor.
ENV LIBGL_ALWAYS_SOFTWARE=1

WORKDIR /reprise
