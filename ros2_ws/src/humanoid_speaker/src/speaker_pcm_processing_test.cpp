#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

#include "humanoid_speaker/pcm_processor.hpp"


namespace
{

void append_s16_le(
  std::vector<uint8_t> & data,
  int16_t sample)
{
  const uint16_t raw =
    static_cast<uint16_t>(sample);

  data.push_back(
    static_cast<uint8_t>(
      raw & 0x00FFU));

  data.push_back(
    static_cast<uint8_t>(
      (raw >> 8U) & 0x00FFU));
}


int16_t read_s16_le(
  const std::vector<uint8_t> & data,
  std::size_t sample_index)
{
  const std::size_t i =
    sample_index * 2U;

  const uint16_t raw =
    static_cast<uint16_t>(data[i]) |
    static_cast<uint16_t>(
      static_cast<uint16_t>(
        data[i + 1U]) << 8U);

  return static_cast<int16_t>(raw);
}


bool check(
  bool condition,
  const std::string & name)
{
  if (condition) {
    std::cout
      << "[PASS] "
      << name
      << std::endl;

    return true;
  }

  std::cout
    << "[FAIL] "
    << name
    << std::endl;

  return false;
}


std::vector<uint8_t>
make_test_frame()
{
  std::vector<uint8_t> data;

  data.reserve(640U);

  const std::vector<int16_t> pattern = {
    1000,
    -1000,
    20000,
    -20000,
    32767,
    -32768,
    12345,
    -12345
  };


  while (data.size() < 640U) {
    for (const auto sample : pattern) {
      if (data.size() >= 640U) {
        break;
      }

      append_s16_le(
        data,
        sample);
    }
  }

  return data;
}

}  // namespace


int main()
{
  bool all_pass = true;


  /*
   * TEST 1:
   * Unity gain must preserve PCM samples.
   */
  {
    auto data =
      make_test_frame();

    const auto before =
      data;

    const auto result =
      humanoid_speaker::PcmProcessor::
      process_s16_le(
        data,
        1.0,
        false);

    all_pass &= check(
      data == before,
      "gain=1.0 preserves PCM bytes");

    all_pass &= check(
      result.samples_processed == 320U,
      "320 samples processed");

    all_pass &= check(
      result.peak_abs == 32768,
      "unity gain peak detected");
  }


  /*
   * TEST 2:
   * Gain 0.5 must scale samples.
   */
  {
    auto data =
      make_test_frame();

    const auto result =
      humanoid_speaker::PcmProcessor::
      process_s16_le(
        data,
        0.5,
        false);

    all_pass &= check(
      read_s16_le(data, 0U) == 500,
      "1000 x 0.5 = 500");

    all_pass &= check(
      read_s16_le(data, 1U) == -500,
      "-1000 x 0.5 = -500");

    all_pass &= check(
      read_s16_le(data, 2U) == 10000,
      "20000 x 0.5 = 10000");

    all_pass &= check(
      read_s16_le(data, 3U) == -10000,
      "-20000 x 0.5 = -10000");

    all_pass &= check(
      result.peak_abs == 16384,
      "gain=0.5 peak = 16384");
  }


  /*
   * TEST 3:
   * Gain zero must create silence.
   */
  {
    auto data =
      make_test_frame();

    const auto result =
      humanoid_speaker::PcmProcessor::
      process_s16_le(
        data,
        0.0,
        false);

    bool all_zero = true;

    for (const auto byte : data) {
      if (byte != 0U) {
        all_zero = false;
        break;
      }
    }

    all_pass &= check(
      all_zero,
      "gain=0.0 produces silence");

    all_pass &= check(
      result.peak_abs == 0,
      "gain=0.0 peak is zero");

    all_pass &= check(
      result.rms == 0.0,
      "gain=0.0 RMS is zero");
  }


  /*
   * TEST 4:
   * Mute must produce silence regardless of gain.
   */
  {
    auto data =
      make_test_frame();

    const auto result =
      humanoid_speaker::PcmProcessor::
      process_s16_le(
        data,
        1.0,
        true);

    bool all_zero = true;

    for (const auto byte : data) {
      if (byte != 0U) {
        all_zero = false;
        break;
      }
    }

    all_pass &= check(
      all_zero,
      "mute produces zero PCM");

    all_pass &= check(
      result.peak_abs == 0,
      "muted peak is zero");

    all_pass &= check(
      result.rms == 0.0,
      "muted RMS is zero");
  }


  /*
   * TEST 5:
   * Payload size must remain unchanged.
   */
  {
    auto data =
      make_test_frame();

    humanoid_speaker::PcmProcessor::
    process_s16_le(
      data,
      0.7,
      false);

    all_pass &= check(
      data.size() == 640U,
      "processing preserves 640-byte payload");
  }


  std::cout << std::endl;

  if (all_pass) {
    std::cout
      << "LAYER 02-07.04 PCM PROCESSING RESULT: PASS"
      << std::endl;

    return 0;
  }


  std::cout
    << "LAYER 02-07.04 PCM PROCESSING RESULT: FAIL"
    << std::endl;

  return 2;
}
