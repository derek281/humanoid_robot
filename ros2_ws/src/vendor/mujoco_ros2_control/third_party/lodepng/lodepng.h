#ifndef ASIMOV_MINIMAL_LODEPNG_H
#define ASIMOV_MINIMAL_LODEPNG_H

#include <string>
#include <vector>

/*
 * Minimal ABI declaration header for the already-installed
 * LodePNG static library.
 *
 * Only the declarations required by:
 *
 *   mujoco_ros2_control
 *   MuJoCo simulate.cc
 *
 * are included here.
 */

typedef enum LodePNGColorType
{
  LCT_GREY = 0,
  LCT_RGB = 2,
  LCT_PALETTE = 3,
  LCT_GREY_ALPHA = 4,
  LCT_RGBA = 6,
  LCT_MAX_OCTET_VALUE = 255
} LodePNGColorType;


/*
 * Error-code description used by mujoco_ros2_control.
 */
const char* lodepng_error_text(
    unsigned code
);


namespace lodepng
{

/*
 * Decode PNG file into an RGBA/RGB byte vector.
 *
 * mujoco_ros2_control uses:
 *
 *   decode(image, width, height, filename)
 */
unsigned decode(
    std::vector<unsigned char>& out,
    unsigned& w,
    unsigned& h,
    const std::string& filename,
    LodePNGColorType colortype = LCT_RGBA,
    unsigned bitdepth = 8
);


/*
 * Encode raw image bytes directly to a PNG file.
 *
 * MuJoCo simulate.cc uses:
 *
 *   encode(path, rgb, width, height, LCT_RGB)
 */
unsigned encode(
    const std::string& filename,
    const unsigned char* in,
    unsigned w,
    unsigned h,
    LodePNGColorType colortype = LCT_RGBA,
    unsigned bitdepth = 8
);

}  // namespace lodepng

#endif  // ASIMOV_MINIMAL_LODEPNG_H
