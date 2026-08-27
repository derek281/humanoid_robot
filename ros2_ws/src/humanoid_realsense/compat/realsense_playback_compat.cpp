#include <dlfcn.h>
#include <librealsense2/rs.h>

#include <cstdio>


extern "C"
const char* rs2_get_device_info(
    const rs2_device* device,
    rs2_camera_info info,
    rs2_error** error)
{
    using get_info_fn =
        const char* (*)(
            const rs2_device*,
            rs2_camera_info,
            rs2_error**);

    static auto real_get_info =
        reinterpret_cast<get_info_fn>(
            dlsym(RTLD_NEXT, "rs2_get_device_info"));

    /*
     * Playback-only compatibility for stairs.db3.
     *
     * Recording:
     *   Intel RealSense 435
     *   Product ID: 0B07
     *
     * Never preload this library for a physical camera.
     */

    if (info == RS2_CAMERA_INFO_PHYSICAL_PORT)
    {
        if (error != nullptr)
        {
            *error = nullptr;
        }

        std::fprintf(
            stderr,
            "[realsense-playback-compat] "
            "PHYSICAL_PORT -> virtual-playback\n");

        return "virtual-playback";
    }

    if (info == RS2_CAMERA_INFO_PRODUCT_ID)
    {
        if (error != nullptr)
        {
            *error = nullptr;
        }

        std::fprintf(
            stderr,
            "[realsense-playback-compat] "
            "PRODUCT_ID -> 0B07 (D435)\n");

        return "0B07";
    }

    if (real_get_info == nullptr)
    {
        if (error != nullptr)
        {
            *error = nullptr;
        }

        return "";
    }

    return real_get_info(
        device,
        info,
        error);
}
