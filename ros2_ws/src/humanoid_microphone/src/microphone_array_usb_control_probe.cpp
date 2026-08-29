#include <libusb-1.0/libusb.h>

#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/bool.hpp"

#include "humanoid_audio_msgs/msg/direction_of_arrival.hpp"

using humanoid_audio_msgs::msg::DirectionOfArrival;


class MicrophoneArrayUsbControlProbe : public rclcpp::Node
{
public:
  MicrophoneArrayUsbControlProbe()
  : Node("microphone_array_usb_control_probe")
  {
    usb_vid_ =
      declare_parameter<int>(
        "usb_vid",
        10374);  // 0x2886

    usb_pid_ =
      declare_parameter<int>(
        "usb_pid",
        26);     // 0x001A

    frame_id_ =
      declare_parameter<std::string>(
        "frame_id",
        "microphone_array_link");

    poll_rate_hz_ =
      declare_parameter<double>(
        "poll_rate_hz",
        20.0);

    speech_energy_threshold_ =
      declare_parameter<double>(
        "speech_energy_threshold",
        0.0);

    usb_timeout_ms_ =
      declare_parameter<int>(
        "usb_timeout_ms",
        1000);

    max_retry_count_ =
      declare_parameter<int>(
        "max_retry_count",
        10);

    reconnect_interval_sec_ =
      declare_parameter<double>(
        "reconnect_interval_sec",
        1.0);


    doa_pub_ =
      create_publisher<DirectionOfArrival>(
        "/microphone_array/doa",
        rclcpp::SensorDataQoS());

    vad_pub_ =
      create_publisher<std_msgs::msg::Bool>(
        "/microphone_array/vad",
        rclcpp::SensorDataQoS());


    const int rc =
      libusb_init(&usb_context_);

    if (rc != LIBUSB_SUCCESS) {
      throw std::runtime_error(
        std::string("libusb_init failed: ") +
        libusb_error_name(rc));
    }


    const auto period =
      std::chrono::duration<double>(
        1.0 / poll_rate_hz_);

    poll_timer_ =
      create_wall_timer(
        std::chrono::duration_cast<
          std::chrono::milliseconds>(period),
        std::bind(
          &MicrophoneArrayUsbControlProbe::poll,
          this));


    RCLCPP_INFO(
      get_logger(),
      "XVF3800 USB control probe started");

    RCLCPP_INFO(
      get_logger(),
      "USB VID:PID = %04x:%04x",
      usb_vid_,
      usb_pid_);

    RCLCPP_INFO(
      get_logger(),
      "DoA source: AEC_AZIMUTH_VALUES[3]");

    RCLCPP_INFO(
      get_logger(),
      "VAD source: AEC_SPENERGY_VALUES[3] > %.6f",
      speech_energy_threshold_);
  }


  ~MicrophoneArrayUsbControlProbe() override
  {
    close_device();

    if (usb_context_ != nullptr) {
      libusb_exit(usb_context_);
      usb_context_ = nullptr;
    }
  }


private:
  static constexpr uint8_t
    CONTROL_SUCCESS = 0;

  static constexpr uint8_t
    SERVICER_COMMAND_RETRY = 64;


  // AEC resource.
  static constexpr uint16_t
    AEC_RESID = 33;

  static constexpr uint16_t
    AEC_AZIMUTH_VALUES_CMD = 75;

  static constexpr uint16_t
    AEC_SPENERGY_VALUES_CMD = 80;


  bool open_device()
  {
    if (usb_handle_ != nullptr) {
      return true;
    }


    usb_handle_ =
      libusb_open_device_with_vid_pid(
        usb_context_,
        static_cast<uint16_t>(usb_vid_),
        static_cast<uint16_t>(usb_pid_));


    if (usb_handle_ == nullptr) {

      const auto now_time =
        now();

      if (
        (now_time - last_missing_log_).seconds() >=
        reconnect_interval_sec_)
      {
        RCLCPP_WARN(
          get_logger(),
          "XVF3800 USB device %04x:%04x not found",
          usb_vid_,
          usb_pid_);

        last_missing_log_ =
          now_time;
      }

      return false;
    }


    RCLCPP_INFO(
      get_logger(),
      "XVF3800 USB control connection established");

    return true;
  }


  void close_device()
  {
    if (usb_handle_ != nullptr) {
      libusb_close(usb_handle_);
      usb_handle_ = nullptr;
    }
  }


  bool read_four_floats(
    uint16_t resid,
    uint16_t cmdid,
    std::array<float, 4> & values)
  {
    if (usb_handle_ == nullptr) {
      return false;
    }


    // XVF host protocol:
    //
    // read command:
    //     wValue = 0x80 | CMDID
    //     wIndex = RESID
    //
    // four floats:
    //     status byte + 4 * float32
    //     = 17 bytes

    constexpr int response_size =
      1 + (4 * sizeof(float));

    std::array<unsigned char, response_size>
      response{};


    for (
      int attempt = 0;
      attempt < max_retry_count_;
      ++attempt)
    {
      const uint16_t read_cmd =
        static_cast<uint16_t>(
          0x80U | cmdid);


      const int transferred =
        libusb_control_transfer(
          usb_handle_,

          LIBUSB_ENDPOINT_IN |
          LIBUSB_REQUEST_TYPE_VENDOR |
          LIBUSB_RECIPIENT_DEVICE,

          0,

          read_cmd,
          resid,

          response.data(),
          static_cast<uint16_t>(
            response.size()),

          static_cast<unsigned int>(
            usb_timeout_ms_));


      if (transferred < 0) {

        RCLCPP_WARN(
          get_logger(),
          "XVF3800 USB control read failed: %s",
          libusb_error_name(transferred));

        close_device();

        return false;
      }


      if (transferred != response_size) {

        RCLCPP_WARN(
          get_logger(),
          "XVF3800 USB response length=%d, expected=%d",
          transferred,
          response_size);

        return false;
      }


      const uint8_t status =
        response[0];


      if (status ==
          SERVICER_COMMAND_RETRY)
      {
        continue;
      }


      if (status !=
          CONTROL_SUCCESS)
      {
        RCLCPP_WARN(
          get_logger(),
          "XVF3800 control status=0x%02x "
          "for RESID=%u CMDID=%u",
          status,
          resid,
          cmdid);

        return false;
      }


      for (
        size_t i = 0;
        i < values.size();
        ++i)
      {
        float value = 0.0F;

        std::memcpy(
          &value,
          response.data() +
            1 +
            i * sizeof(float),
          sizeof(float));

        values[i] =
          value;
      }


      return true;
    }


    RCLCPP_WARN(
      get_logger(),
      "XVF3800 command retry limit exceeded "
      "for RESID=%u CMDID=%u",
      resid,
      cmdid);

    return false;
  }


  static double normalize_degrees(
    double degrees)
  {
    while (degrees < 0.0) {
      degrees += 360.0;
    }

    while (degrees >= 360.0) {
      degrees -= 360.0;
    }

    return degrees;
  }


  void poll()
  {
    if (!open_device()) {
      return;
    }


    std::array<float, 4>
      azimuths{};

    std::array<float, 4>
      energies{};


    if (!read_four_floats(
        AEC_RESID,
        AEC_AZIMUTH_VALUES_CMD,
        azimuths))
    {
      return;
    }


    if (!read_four_floats(
        AEC_RESID,
        AEC_SPENERGY_VALUES_CMD,
        energies))
    {
      return;
    }


    // Vendor map:
    //
    // index 0 = focused beam 1
    // index 1 = focused beam 2
    // index 2 = free-running beam
    // index 3 = auto-selected beam

    const double azimuth_rad =
      static_cast<double>(
        azimuths[3]);


    constexpr double
      RAD_TO_DEG =
        180.0 /
        3.14159265358979323846;


    double azimuth_deg =
      azimuth_rad *
      RAD_TO_DEG;


    const bool azimuth_valid =
      std::isfinite(
        azimuth_deg);


    if (azimuth_valid) {
      azimuth_deg =
        normalize_degrees(
          azimuth_deg);
    }


    const double speech_energy =
      static_cast<double>(
        energies[3]);


    const bool speech_detected =
      std::isfinite(
        speech_energy) &&
      speech_energy >
        speech_energy_threshold_;


    const auto stamp =
      now();


    DirectionOfArrival doa;

    doa.header.stamp =
      stamp;

    doa.header.frame_id =
      frame_id_;

    doa.azimuth_deg =
      azimuth_valid ?
      static_cast<float>(
        azimuth_deg) :
      0.0F;

    doa.speech_detected =
      speech_detected;

    doa.valid =
      azimuth_valid;


    doa_pub_->publish(
      doa);


    std_msgs::msg::Bool vad;

    vad.data =
      speech_detected;

    vad_pub_->publish(
      vad);
  }


  int usb_vid_;
  int usb_pid_;

  std::string frame_id_;

  double poll_rate_hz_;
  double speech_energy_threshold_;

  int usb_timeout_ms_;
  int max_retry_count_;

  double reconnect_interval_sec_;


  libusb_context *
    usb_context_{nullptr};

  libusb_device_handle *
    usb_handle_{nullptr};


  rclcpp::Time
    last_missing_log_{0, 0, RCL_ROS_TIME};


  rclcpp::Publisher<
    DirectionOfArrival>::SharedPtr
    doa_pub_;

  rclcpp::Publisher<
    std_msgs::msg::Bool>::SharedPtr
    vad_pub_;

  rclcpp::TimerBase::SharedPtr
    poll_timer_;
};


int main(
  int argc,
  char * argv[])
{
  rclcpp::init(
    argc,
    argv);

  rclcpp::spin(
    std::make_shared<
      MicrophoneArrayUsbControlProbe>());

  rclcpp::shutdown();

  return 0;
}
