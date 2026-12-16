cmake_minimum_required(VERSION 3.20)
project(rnnoise
    VERSION 0.2.0
    DESCRIPTION "Real-time Recurrent Neural Network Noise Suppression Library"
    HOMEPAGE_URL "https://github.com/xiph/rnnoise"
    LANGUAGES C
)

set(CMAKE_C_STANDARD 99)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS ON)

# ---------------------------------------------------------------------------
# Build Options
# ---------------------------------------------------------------------------
option(BUILD_SHARED_LIBS "Build rnnoise as a shared library (DLL on Windows, .so on Linux)" ON)
option(RNNOISE_BUILD_DEMO "Build the rnnoise_demo command-line tool" ON)
option(RNNOISE_ENABLE_X86_RTCD "Enable x86 Runtime CPU Detection (SSE4.1 / AVX2)" OFF)

# ---------------------------------------------------------------------------
# Resolve Upstream RNNoise Source Tree
# ---------------------------------------------------------------------------
set(RNNOISE_FOUND_SRC FALSE)

if(DEFINED RNNOISE_SOURCE_DIR AND EXISTS "${RNNOISE_SOURCE_DIR}/src/denoise.c")
    set(RNNOISE_SRC_DIR "${RNNOISE_SOURCE_DIR}/src")
    set(RNNOISE_INC_DIR "${RNNOISE_SOURCE_DIR}/include")
    set(RNNOISE_FOUND_SRC TRUE)
    message(STATUS "Using explicitly provided RNNoise source directory: ${RNNOISE_SOURCE_DIR}")
elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/upstream/src/denoise.c")
    set(RNNOISE_SRC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/upstream/src")
    set(RNNOISE_INC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/upstream/include")
    set(RNNOISE_FOUND_SRC TRUE)
    message(STATUS "Found local upstream RNNoise source directory: ${CMAKE_CURRENT_SOURCE_DIR}/upstream")
elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/src/denoise.c")
    set(RNNOISE_SRC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/src")
    set(RNNOISE_INC_DIR "${CMAKE_CURRENT_SOURCE_DIR}/include")
    set(RNNOISE_FOUND_SRC TRUE)
    message(STATUS "Found RNNoise source in project root src/")
else()
    # Automatically fetch official xiph/rnnoise repository
    message(STATUS "Upstream RNNoise source not found locally. Fetching via FetchContent from xiph/rnnoise...")
    include(FetchContent)
    FetchContent_Declare(
        xiph_rnnoise
        GIT_REPOSITORY https://github.com/xiph/rnnoise.git
        GIT_TAG        master
        GIT_SHALLOW    TRUE
    )
    FetchContent_MakeAvailable(xiph_rnnoise)
    set(RNNOISE_SRC_DIR "${xiph_rnnoise_SOURCE_DIR}/src")
    set(RNNOISE_INC_DIR "${xiph_rnnoise_SOURCE_DIR}/include")
    set(RNNOISE_FOUND_SRC TRUE)
endif()

# ---------------------------------------------------------------------------
# Ensure Pretrained Model Data Exists
# ---------------------------------------------------------------------------
if(NOT EXISTS "${RNNOISE_SRC_DIR}/rnnoise_data.c")
    message(STATUS "Embedded model weights (${RNNOISE_SRC_DIR}/rnnoise_data.c) not found. Triggering automated downloader...")
    find_package(Python3 COMPONENTS Interpreter REQUIRED)
    execute_process(
        COMMAND ${Python3_EXECUTABLE} "${CMAKE_CURRENT_SOURCE_DIR}/scripts/download_model.py" --dest "${RNNOISE_SRC_DIR}"
        RESULT_VARIABLE DOWNLOAD_RET
    )
    if(NOT DOWNLOAD_RET EQUAL 0)
        message(FATAL_ERROR "Failed to download and extract official RNNoise neural network model weights!")
    endif()
endif()

# ---------------------------------------------------------------------------
# Source Files
# ---------------------------------------------------------------------------
set(RNNOISE_SOURCES
    ${RNNOISE_SRC_DIR}/celt_lpc.c
    ${RNNOISE_SRC_DIR}/denoise.c
    ${RNNOISE_SRC_DIR}/kiss_fft.c
    ${RNNOISE_SRC_DIR}/nnet.c
    ${RNNOISE_SRC_DIR}/nnet_default.c
    ${RNNOISE_SRC_DIR}/parse_lpcnet_weights.c
    ${RNNOISE_SRC_DIR}/pitch.c
    ${RNNOISE_SRC_DIR}/rnn.c
    ${RNNOISE_SRC_DIR}/rnnoise_data.c
    ${RNNOISE_SRC_DIR}/rnnoise_tables.c
)

# Optional x86 Runtime CPU Detection (RTCD)
if(RNNOISE_ENABLE_X86_RTCD)
    message(STATUS "Enabling x86 RTCD (Runtime CPU Detection) with AVX2 and SSE4.1 support")
    list(APPEND RNNOISE_SOURCES
        ${RNNOISE_SRC_DIR}/x86/x86cpu.c
        ${RNNOISE_SRC_DIR}/x86/x86_dnn_map.c
        ${RNNOISE_SRC_DIR}/x86/nnet_sse4_1.c
        ${RNNOISE_SRC_DIR}/x86/nnet_avx2.c
    )
    if(MSVC)
        set_source_files_properties(${RNNOISE_SRC_DIR}/x86/nnet_avx2.c PROPERTIES COMPILE_FLAGS "/arch:AVX2")
    else()
        set_source_files_properties(${RNNOISE_SRC_DIR}/x86/nnet_sse4_1.c PROPERTIES COMPILE_FLAGS "-msse4.1")
        set_source_files_properties(${RNNOISE_SRC_DIR}/x86/nnet_avx2.c PROPERTIES COMPILE_FLAGS "-mavx2 -mfma")
    endif()
endif()

# Module definition file on Windows to guarantee clean exported C symbols
if(WIN32 AND BUILD_SHARED_LIBS)
    list(APPEND RNNOISE_SOURCES "${CMAKE_CURRENT_SOURCE_DIR}/rnnoise.def")
endif()

# ---------------------------------------------------------------------------
# Target Definition
# ---------------------------------------------------------------------------
add_library(rnnoise ${RNNOISE_SOURCES})

set_target_properties(rnnoise PROPERTIES
    OUTPUT_NAME "rnnoise"
    ARCHIVE_OUTPUT_NAME "rnnoise"
    SOVERSION 0
    VERSION 0.4.1
    WINDOWS_EXPORT_ALL_SYMBOLS TRUE
)

# On Windows, ensure DLL name is exactly rnnoise.dll (not librnnoise.dll)
if(WIN32)
    set_target_properties(rnnoise PROPERTIES PREFIX "")
endif()

# Include directories
target_include_directories(rnnoise
    PUBLIC
        $<BUILD_INTERFACE:${RNNOISE_INC_DIR}>
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
        $<INSTALL_INTERFACE:include>
    PRIVATE
        ${RNNOISE_SRC_DIR}
)

# Compile definitions
target_compile_definitions(rnnoise
    PRIVATE
        RNNOISE_BUILD
        DISABLE_DEBUG_FLOAT=1
        $<$<BOOL:${WIN32}>:_CRT_SECURE_NO_WARNINGS>
        $<$<BOOL:${WIN32}>:_USE_MATH_DEFINES>
        $<$<BOOL:${BUILD_SHARED_LIBS}>:DLL_EXPORT>
        $<$<BOOL:${RNNOISE_ENABLE_X86_RTCD}>:RNN_ENABLE_X86_RTCD=1>
)

# Compiler-specific options
if(MSVC)
    # /bigobj is essential for the 75MB rnnoise_data.c weights table
    target_compile_options(rnnoise PRIVATE /bigobj /O2 /W3 /MP)
else()
    target_compile_options(rnnoise PRIVATE -O3 -Wall -Wextra)
    include(CheckCCompilerFlag)
    check_c_compiler_flag(-fvisibility=hidden COMPILER_HAS_HIDDEN_VISIBILITY)
    if(COMPILER_HAS_HIDDEN_VISIBILITY)
        set_target_properties(rnnoise PROPERTIES C_VISIBILITY_PRESET hidden)
    endif()

    find_library(MATH_LIB m)
    if(MATH_LIB)
        target_link_libraries(rnnoise PRIVATE ${MATH_LIB})
    endif()
endif()

# ---------------------------------------------------------------------------
# Demo Application (rnnoise_demo)
# ---------------------------------------------------------------------------
if(RNNOISE_BUILD_DEMO)
    set(DEMO_SRC "")
    if(EXISTS "${RNNOISE_SRC_DIR}/../examples/rnnoise_demo.c")
        set(DEMO_SRC "${RNNOISE_SRC_DIR}/../examples/rnnoise_demo.c")
    elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/examples/rnnoise_demo.c")
        set(DEMO_SRC "${CMAKE_CURRENT_SOURCE_DIR}/examples/rnnoise_demo.c")
    endif()

    if(DEMO_SRC)
        add_executable(rnnoise_demo "${DEMO_SRC}")
        target_link_libraries(rnnoise_demo PRIVATE rnnoise)
        target_include_directories(rnnoise_demo PRIVATE ${RNNOISE_INC_DIR} ${CMAKE_CURRENT_SOURCE_DIR}/include)
        if(MSVC)
            target_compile_definitions(rnnoise_demo PRIVATE _CRT_SECURE_NO_WARNINGS)
        endif()
    endif()
endif()

# ---------------------------------------------------------------------------
# Installation Targets
# ---------------------------------------------------------------------------
include(GNUInstallDirs)

install(TARGETS rnnoise
    EXPORT rnnoise-targets
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
)

if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/include/rnnoise.h")
    install(FILES "${CMAKE_CURRENT_SOURCE_DIR}/include/rnnoise.h" DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
elseif(EXISTS "${RNNOISE_INC_DIR}/rnnoise.h")
    install(FILES "${RNNOISE_INC_DIR}/rnnoise.h" DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
endif()

if(TARGET rnnoise_demo)
    install(TARGETS rnnoise_demo RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
endif()
