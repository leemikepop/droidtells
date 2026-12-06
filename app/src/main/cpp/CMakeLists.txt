# libdroidtells.so: native ABI, system property and Vulkan probes, called through JNI by NativeCollector and GpuCollector.
cmake_minimum_required(VERSION 3.22.1)
project(droidtells LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(droidtells SHARED
    jni_entry.cpp
    probes/abi.cpp
    probes/props.cpp
    probes/vulkan.cpp
)
target_include_directories(droidtells PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(droidtells PRIVATE -Wall -Wextra)
target_link_libraries(droidtells PRIVATE log)
# 16 KB page images need 16 KB aligned LOAD segments.
target_link_options(droidtells PRIVATE "-Wl,-z,max-page-size=16384")
