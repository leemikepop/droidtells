# Placeholder so externalNativeBuild has something to build; Task 6 replaces it
# with the real native collector.
cmake_minimum_required(VERSION 3.22.1)
project(droidtells LANGUAGES CXX)

add_library(droidtells SHARED placeholder.cpp)
target_link_options(droidtells PRIVATE "-Wl,-z,max-page-size=16384")
