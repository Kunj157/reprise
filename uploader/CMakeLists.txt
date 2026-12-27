cmake_minimum_required(VERSION 3.20)
project(reprise_uploader CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
add_compile_options(-Wall -Wextra -Wpedantic -Werror)

# It needs no ROS, so it also runs next to a robot in its own small container.
find_package(CURL REQUIRED)
find_package(OpenSSL REQUIRED)
find_package(nlohmann_json REQUIRED)

add_executable(reprise-uploader src/main.cpp)
target_link_libraries(reprise-uploader CURL::libcurl OpenSSL::Crypto nlohmann_json::nlohmann_json)
install(TARGETS reprise-uploader)

enable_testing()
add_executable(test_files test/test_files.cpp)
target_link_libraries(test_files OpenSSL::Crypto nlohmann_json::nlohmann_json)
add_test(NAME files COMMAND test_files)
