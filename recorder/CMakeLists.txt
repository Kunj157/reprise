cmake_minimum_required(VERSION 3.20)
project(reprise_recorder CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_compile_options(-Wall -Wextra -Wpedantic -Werror)

find_package(ament_cmake REQUIRED)
set(packages action_msgs geometry_msgs nav_msgs rclcpp rosbag2_cpp rosbag2_storage std_msgs tf2_msgs)
foreach(package ${packages})
  find_package(${package} REQUIRED)
endforeach()

add_executable(recorder src/recorder.cpp)
ament_target_dependencies(recorder ${packages})
install(TARGETS recorder DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  enable_testing()
  foreach(name window goals)
    add_executable(test_${name} test/test_${name}.cpp)
    add_test(NAME ${name} COMMAND test_${name})
  endforeach()
endif()

ament_package()
