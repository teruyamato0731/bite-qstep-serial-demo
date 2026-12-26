cmake_minimum_required(VERSION 3.21)
project(bite_qstep_serial LANGUAGES C CXX)

include(FetchContent)
if(POLICY CMP0135)
    cmake_policy(SET CMP0135 NEW)
endif()
set(BUILD_TESTING OFF CACHE BOOL "Disable dependency tests")
FetchContent_Declare(bite
    URL https://github.com/teruyamato0731/bite-cpp/releases/download/v0.7.0/bite-cpp-0.7.0.tar.gz
    URL_HASH SHA256=52a514bab9689919ae42e3959ab0c4332abecadfb6f0ecda306bac9c7f8329e8
)
FetchContent_Declare(qstep
    URL https://github.com/teruyamato0731/qstep-cpp/releases/download/v0.1.0/qstep-cpp-0.1.0.tar.gz
    URL_HASH SHA256=03453decdbcd0a70d1283b80bf0b6de44a2844118ef364cdb285869a57ea2adb
)
FetchContent_Declare(cobs
    URL https://github.com/cmcqueen/cobs-c/archive/387eee8a118158a9f31c0f7fec453aca4b21a288.tar.gz
    URL_HASH SHA256=46c4d85c4f1385bf489bb6c1783f268923ad775ee0450edc94f925cd4042ec54
)
FetchContent_MakeAvailable(bite qstep cobs)
add_executable(device device.cpp)
target_compile_features(device PRIVATE cxx_std_23)
target_link_libraries(device PRIVATE bite::bite qstep::qstep cobs)
