#include <alsa/asoundlib.h>
#include <libusb-1.0/libusb.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/bool.hpp"

#include "humanoid_audio_msgs/msg/audio_frame.hpp"
#include "humanoid_audio_msgs/msg/direction_of_arrival.hpp"

using humanoid_audio_msgs::msg::AudioFrame;
using humanoid_audio_msgs::msg::DirectionOfArrival;


class MicrophoneArrayBroadcaster : public rclcpp::Node
{
public:
  MicrophoneArrayBroadcaster()
  : Node("microphone_array_broadcaster")
  {
    // ------------------------------------------------------
    // Hardware backend
    // ------------------------------------------------------

    backend_ =
      declare_parameter<std::string>(
        "backend",
        "xvf3800");


    // ------------------------------------------------------
    // ALSA parameters
    // ------------------------------------------------------

    alsa_device_ =
      declare_parameter<std::string>(
        "alsa_device",
        "hw:CARD=ReSpeaker,DEV=0");

    sample_rate_ =
      declare_parameter<int>(
        "sample_rate",
        16000);

    input_channels_ =
      declare_parameter<int>(
        "input_channels",
        6);

    samples_per_frame_ =
      declare_parameter<int>(
        "samples_per_frame",
        320);

    input_format_parameter_ =
      declare_parameter<std::string>(
        "input_format",
        "auto");

    s32_to_s16_shift_bits_ =
      declare_parameter<int>(
        "s32_to_s16_shift_bits",
        16);

    alsa_reconnect_delay_ms_ =
      declare_parameter<int>(
        "alsa_reconnect_delay_ms",
        1000);


    // ------------------------------------------------------
    // USB control parameters
    // ------------------------------------------------------

    usb_control_enabled_ =
      declare_parameter<bool>(
        "usb_control_enabled",
        true);

    usb_vid_ =
      declare_parameter<int>(
        "usb_vid",
        0x2886);

    usb_pid_ =
      declare_parameter<int>(
        "usb_pid",
        0x001A);

    usb_poll_rate_hz_ =
      declare_parameter<double>(
        "usb_poll_rate_hz",
        20.0);

    usb_timeout_ms_ =
      declare_parameter<int>(
        "usb_timeout_ms",
        1000);

    usb_max_retry_count_ =
      declare_parameter<int>(
        "usb_max_retry_count",
        100);

    usb_reconnect_interval_sec_ =
      declare_parameter<double>(
        "usb_reconnect_interval_sec",
        1.0);

    speech_energy_threshold_ =
      declare_parameter<double>(
        "speech_energy_threshold",
        0.0);


    // ------------------------------------------------------
    // Common
    // ------------------------------------------------------

    frame_id_ =
      declare_parameter<std::string>(
        "frame_id",
        "microphone_array_link");


    // ------------------------------------------------------
    // Virtual XVF3800 parameters
    // ------------------------------------------------------

    virtual_channel_frequencies_hz_ =
      declare_parameter<std::vector<double>>(
        "virtual_channel_frequencies_hz",
        {
          400.0,
          500.0,
          600.0,
          700.0,
          800.0,
          900.0
        });

    virtual_amplitude_ =
      declare_parameter<double>(
        "virtual_amplitude",
        0.15);

    virtual_doa_deg_ =
      declare_parameter<double>(
        "virtual_doa_deg",
        45.0);

    virtual_vad_ =
      declare_parameter<bool>(
        "virtual_vad",
        true);

    virtual_fault_mode_ =
      declare_parameter<std::string>(
        "virtual_fault_mode",
        "nominal");


    if (
      backend_ != "xvf3800" &&
      backend_ != "virtual")
    {
      throw std::runtime_error(
        "backend must be 'xvf3800' or 'virtual'");
    }


    if (backend_ == "virtual") {

      if (
        virtual_channel_frequencies_hz_.size()
        != 6)
      {
        throw std::runtime_error(
          "virtual_channel_frequencies_hz "
          "must contain exactly 6 frequencies");
      }

      if (
        virtual_amplitude_ < 0.0 ||
        virtual_amplitude_ > 1.0)
      {
        throw std::runtime_error(
          "virtual_amplitude must be in [0,1]");
      }


      const std::array<std::string, 8>
        valid_faults{
          "nominal",
          "audio_disconnect",
          "usb_disconnect",
          "stale_audio",
          "zero_audio",
          "invalid_doa",
          "no_doa",
          "no_vad"
        };


      if (
        std::find(
          valid_faults.begin(),
          valid_faults.end(),
          virtual_fault_mode_)
        == valid_faults.end())
      {
        throw std::runtime_error(
          "Unsupported virtual_fault_mode: " +
          virtual_fault_mode_);
      }
    }


    if (sample_rate_ <= 0) {
      throw std::runtime_error(
        "sample_rate must be > 0");
    }

    if (input_channels_ != 6) {
      throw std::runtime_error(
        "XVF3800 production broadcaster requires "
        "exactly 6 USB input channels");
    }

    if (samples_per_frame_ <= 0) {
      throw std::runtime_error(
        "samples_per_frame must be > 0");
    }

    if (usb_poll_rate_hz_ <= 0.0) {
      throw std::runtime_error(
        "usb_poll_rate_hz must be > 0");
    }


    // ------------------------------------------------------
    // ROS publishers
    // ------------------------------------------------------

    const auto qos =
      rclcpp::SensorDataQoS();


    conference_pub_ =
      create_publisher<AudioFrame>(
        "/microphone_array/audio/conference",
        qos);

    asr_pub_ =
      create_publisher<AudioFrame>(
        "/microphone_array/audio/asr",
        qos);

    raw_pub_ =
      create_publisher<AudioFrame>(
        "/microphone_array/audio/raw",
        qos);


    doa_pub_ =
      create_publisher<DirectionOfArrival>(
        "/microphone_array/doa",
        qos);

    vad_pub_ =
      create_publisher<std_msgs::msg::Bool>(
        "/microphone_array/vad",
        qos);


    // ------------------------------------------------------
    // Virtual XVF3800 backend
    // ------------------------------------------------------

    running_.store(true);


    if (backend_ == "virtual") {

      input_format_ =
        InputFormat::S16_LE;

      alsa_format_ =
        SND_PCM_FORMAT_S16_LE;


      const auto audio_period =
        std::chrono::duration<double>(
          static_cast<double>(
            samples_per_frame_) /
          static_cast<double>(
            sample_rate_));


      virtual_audio_timer_ =
        create_wall_timer(
          std::chrono::duration_cast<
            std::chrono::milliseconds>(
              audio_period),
          std::bind(
            &MicrophoneArrayBroadcaster::
              virtual_audio_callback,
            this));


      const auto metadata_period =
        std::chrono::duration<double>(
          1.0 / usb_poll_rate_hz_);


      virtual_metadata_timer_ =
        create_wall_timer(
          std::chrono::duration_cast<
            std::chrono::milliseconds>(
              metadata_period),
          std::bind(
            &MicrophoneArrayBroadcaster::
              virtual_metadata_callback,
            this));


      RCLCPP_INFO(
        get_logger(),
        "========================================");

      RCLCPP_INFO(
        get_logger(),
        "Virtual XVF3800 backend started");

      RCLCPP_INFO(
        get_logger(),
        "Simulated hardware: %d Hz, 6 ch, S16_LE",
        sample_rate_);

      RCLCPP_INFO(
        get_logger(),
        "Audio frame: %d samples, %.1f Hz",
        samples_per_frame_,
        static_cast<double>(
          sample_rate_) /
        static_cast<double>(
          samples_per_frame_));

      RCLCPP_INFO(
        get_logger(),
        "Metadata rate: %.1f Hz",
        usb_poll_rate_hz_);

      RCLCPP_INFO(
        get_logger(),
        "Fault mode: %s",
        virtual_fault_mode_.c_str());

      RCLCPP_INFO(
        get_logger(),
        "CH0=400Hz conference, CH1=500Hz ASR, "
        "CH2-CH5=600/700/800/900Hz raw");

      RCLCPP_INFO(
        get_logger(),
        "========================================");

      return;
    }


    // ------------------------------------------------------
    // libusb initialization
    // ------------------------------------------------------

    if (usb_control_enabled_) {

      const int rc =
        libusb_init(&usb_context_);

      if (rc != LIBUSB_SUCCESS) {
        throw std::runtime_error(
          std::string(
            "libusb_init failed: ") +
          libusb_error_name(rc));
      }


      const auto usb_period =
        std::chrono::duration<double>(
          1.0 / usb_poll_rate_hz_);


      usb_timer_ =
        create_wall_timer(
          std::chrono::duration_cast<
            std::chrono::milliseconds>(
              usb_period),
          std::bind(
            &MicrophoneArrayBroadcaster::
              usb_poll_callback,
            this));
    }


    // ------------------------------------------------------
    // ALSA capture thread
    // ------------------------------------------------------

    running_.store(true);

    capture_thread_ =
      std::thread(
        &MicrophoneArrayBroadcaster::
          capture_loop,
        this);


    RCLCPP_INFO(
      get_logger(),
      "========================================");

    RCLCPP_INFO(
      get_logger(),
      "XVF3800 production broadcaster started");

    RCLCPP_INFO(
      get_logger(),
      "ALSA='%s', rate=%d, channels=%d, "
      "samples/frame=%d",
      alsa_device_.c_str(),
      sample_rate_,
      input_channels_,
      samples_per_frame_);

    RCLCPP_INFO(
      get_logger(),
      "USB control=%s VID:PID=%04x:%04x "
      "poll=%.1f Hz",
      usb_control_enabled_ ? "enabled" : "disabled",
      usb_vid_,
      usb_pid_,
      usb_poll_rate_hz_);

    RCLCPP_INFO(
      get_logger(),
      "Publishing audio + DoA + VAD");

    RCLCPP_INFO(
      get_logger(),
      "========================================");
  }


  ~MicrophoneArrayBroadcaster() override
  {
    running_.store(false);

    {
      std::lock_guard<std::mutex>
        lock(alsa_mutex_);

      if (pcm_ != nullptr) {
        snd_pcm_drop(pcm_);
      }
    }

    if (capture_thread_.joinable()) {
      capture_thread_.join();
    }

    close_pcm();

    close_usb();

    if (usb_context_ != nullptr) {
      libusb_exit(usb_context_);
      usb_context_ = nullptr;
    }
  }


private:
  // ======================================================
  // ALSA
  // ======================================================

  enum class InputFormat
  {
    S16_LE,
    S32_LE
  };


  void close_pcm()
  {
    std::lock_guard<std::mutex>
      lock(alsa_mutex_);

    if (pcm_ != nullptr) {
      snd_pcm_close(pcm_);
      pcm_ = nullptr;
    }
  }


  bool choose_input_format(
    snd_pcm_hw_params_t * params)
  {
    if (input_format_parameter_ == "S16_LE") {

      if (snd_pcm_hw_params_test_format(
          pcm_,
          params,
          SND_PCM_FORMAT_S16_LE) != 0)
      {
        RCLCPP_ERROR(
          get_logger(),
          "Requested S16_LE is unsupported");

        return false;
      }

      input_format_ =
        InputFormat::S16_LE;

      alsa_format_ =
        SND_PCM_FORMAT_S16_LE;

      return true;
    }


    if (input_format_parameter_ == "S32_LE") {

      if (snd_pcm_hw_params_test_format(
          pcm_,
          params,
          SND_PCM_FORMAT_S32_LE) != 0)
      {
        RCLCPP_ERROR(
          get_logger(),
          "Requested S32_LE is unsupported");

        return false;
      }

      input_format_ =
        InputFormat::S32_LE;

      alsa_format_ =
        SND_PCM_FORMAT_S32_LE;

      return true;
    }


    if (input_format_parameter_ != "auto") {
      RCLCPP_ERROR(
        get_logger(),
        "input_format must be auto, S16_LE, or S32_LE");

      return false;
    }


    if (snd_pcm_hw_params_test_format(
        pcm_,
        params,
        SND_PCM_FORMAT_S16_LE) == 0)
    {
      input_format_ =
        InputFormat::S16_LE;

      alsa_format_ =
        SND_PCM_FORMAT_S16_LE;

      return true;
    }


    if (snd_pcm_hw_params_test_format(
        pcm_,
        params,
        SND_PCM_FORMAT_S32_LE) == 0)
    {
      input_format_ =
        InputFormat::S32_LE;

      alsa_format_ =
        SND_PCM_FORMAT_S32_LE;

      return true;
    }


    RCLCPP_ERROR(
      get_logger(),
      "Neither S16_LE nor S32_LE is supported");

    return false;
  }


  bool open_pcm()
  {
    close_pcm();

    {
      std::lock_guard<std::mutex>
        lock(alsa_mutex_);

      const int rc =
        snd_pcm_open(
          &pcm_,
          alsa_device_.c_str(),
          SND_PCM_STREAM_CAPTURE,
          0);

      if (rc < 0) {
        pcm_ = nullptr;

        RCLCPP_WARN(
          get_logger(),
          "Cannot open ALSA '%s': %s",
          alsa_device_.c_str(),
          snd_strerror(rc));

        return false;
      }
    }


    snd_pcm_hw_params_t * params;
    snd_pcm_hw_params_alloca(&params);


    int rc =
      snd_pcm_hw_params_any(
        pcm_,
        params);

    if (rc < 0) {
      close_pcm();
      return false;
    }


    rc =
      snd_pcm_hw_params_set_access(
        pcm_,
        params,
        SND_PCM_ACCESS_RW_INTERLEAVED);

    if (rc < 0) {
      close_pcm();
      return false;
    }


    if (!choose_input_format(params)) {
      close_pcm();
      return false;
    }


    rc =
      snd_pcm_hw_params_set_format(
        pcm_,
        params,
        alsa_format_);

    if (rc < 0) {
      close_pcm();
      return false;
    }


    unsigned int rate =
      static_cast<unsigned int>(
        sample_rate_);

    int direction = 0;


    rc =
      snd_pcm_hw_params_set_rate_near(
        pcm_,
        params,
        &rate,
        &direction);

    if (rc < 0 ||
        rate !=
        static_cast<unsigned int>(
          sample_rate_))
    {
      RCLCPP_ERROR(
        get_logger(),
        "Exact %d Hz capture unavailable",
        sample_rate_);

      close_pcm();
      return false;
    }


    rc =
      snd_pcm_hw_params_set_channels(
        pcm_,
        params,
        static_cast<unsigned int>(
          input_channels_));

    if (rc < 0) {
      RCLCPP_ERROR(
        get_logger(),
        "Cannot configure 6 channels: %s",
        snd_strerror(rc));

      close_pcm();
      return false;
    }


    snd_pcm_uframes_t period =
      static_cast<snd_pcm_uframes_t>(
        samples_per_frame_);

    direction = 0;


    rc =
      snd_pcm_hw_params_set_period_size_near(
        pcm_,
        params,
        &period,
        &direction);

    if (rc < 0) {
      close_pcm();
      return false;
    }


    snd_pcm_uframes_t buffer_size =
      period * 4;


    rc =
      snd_pcm_hw_params_set_buffer_size_near(
        pcm_,
        params,
        &buffer_size);

    if (rc < 0) {
      close_pcm();
      return false;
    }


    rc =
      snd_pcm_hw_params(
        pcm_,
        params);

    if (rc < 0) {
      close_pcm();
      return false;
    }


    rc =
      snd_pcm_prepare(
        pcm_);

    if (rc < 0) {
      close_pcm();
      return false;
    }


    RCLCPP_INFO(
      get_logger(),
      "ALSA capture connected: %s, "
      "%d Hz, 6 ch, %s",
      alsa_device_.c_str(),
      sample_rate_,
      snd_pcm_format_name(
        alsa_format_));

    return true;
  }


  size_t bytes_per_input_sample() const
  {
    if (input_format_ ==
        InputFormat::S16_LE)
    {
      return 2U;
    }

    return 4U;
  }


  bool recover_pcm(int error)
  {
    if (error == -EPIPE) {

      RCLCPP_WARN(
        get_logger(),
        "ALSA XRUN");

      return
        snd_pcm_prepare(pcm_) >= 0;
    }


    if (error == -ESTRPIPE) {

      int rc = 0;

      do {
        rc =
          snd_pcm_resume(pcm_);

        if (rc == -EAGAIN) {
          std::this_thread::sleep_for(
            std::chrono::milliseconds(100));
        }

      } while (
        rc == -EAGAIN &&
        running_.load());


      if (rc < 0) {
        rc =
          snd_pcm_prepare(pcm_);
      }

      return rc >= 0;
    }


    return false;
  }


  bool capture_frame(
    std::vector<uint8_t> & buffer)
  {
    const size_t sample_bytes =
      bytes_per_input_sample();

    const size_t bytes =
      static_cast<size_t>(
        samples_per_frame_) *
      static_cast<size_t>(
        input_channels_) *
      sample_bytes;

    buffer.resize(bytes);


    snd_pcm_uframes_t done = 0;


    while (
      running_.load() &&
      done <
      static_cast<snd_pcm_uframes_t>(
        samples_per_frame_))
    {
      const size_t offset =
        static_cast<size_t>(done) *
        static_cast<size_t>(
          input_channels_) *
        sample_bytes;


      snd_pcm_sframes_t rc =
        snd_pcm_readi(
          pcm_,
          buffer.data() + offset,
          static_cast<snd_pcm_uframes_t>(
            samples_per_frame_) -
            done);


      if (rc < 0) {

        if (recover_pcm(
            static_cast<int>(rc)))
        {
          done = 0;
          continue;
        }

        return false;
      }


      if (rc > 0) {
        done +=
          static_cast<snd_pcm_uframes_t>(
            rc);
      }
    }


    return
      done ==
      static_cast<snd_pcm_uframes_t>(
        samples_per_frame_);
  }


  int16_t read_input_sample(
    const std::vector<uint8_t> & buffer,
    size_t frame,
    size_t channel) const
  {
    const size_t index =
      frame *
      static_cast<size_t>(
        input_channels_) +
      channel;


    if (input_format_ ==
        InputFormat::S16_LE)
    {
      int16_t value = 0;

      std::memcpy(
        &value,
        buffer.data() +
          index * 2U,
        sizeof(value));

      return value;
    }


    int32_t value32 = 0;

    std::memcpy(
      &value32,
      buffer.data() +
        index * 4U,
      sizeof(value32));


    const int shift =
      std::clamp(
        s32_to_s16_shift_bits_,
        0,
        24);


    int64_t converted =
      static_cast<int64_t>(
        value32) >> shift;


    converted =
      std::clamp<int64_t>(
        converted,
        -32768,
        32767);


    return
      static_cast<int16_t>(
        converted);
  }


  static void append_s16(
    std::vector<uint8_t> & output,
    int16_t sample)
  {
    const uint16_t value =
      static_cast<uint16_t>(
        sample);

    output.push_back(
      static_cast<uint8_t>(
        value & 0xFF));

    output.push_back(
      static_cast<uint8_t>(
        (value >> 8) &
        0xFF));
  }


  AudioFrame make_audio_frame(
    const rclcpp::Time & stamp,
    uint16_t channels,
    std::vector<uint8_t> && data)
  {
    AudioFrame msg;

    msg.header.stamp =
      stamp;

    msg.header.frame_id =
      frame_id_;

    msg.sample_rate =
      static_cast<uint32_t>(
        sample_rate_);

    msg.channels =
      channels;

    msg.samples_per_channel =
      static_cast<uint32_t>(
        samples_per_frame_);

    msg.encoding =
      "S16_LE";

    msg.data =
      std::move(data);

    return msg;
  }


  void publish_audio(
    const std::vector<uint8_t> & input)
  {
    std::vector<uint8_t>
      conference;

    std::vector<uint8_t>
      asr;

    std::vector<uint8_t>
      raw;


    conference.reserve(
      samples_per_frame_ * 2U);

    asr.reserve(
      samples_per_frame_ * 2U);

    raw.reserve(
      samples_per_frame_ *
      4U *
      2U);


    for (
      size_t frame = 0;
      frame <
        static_cast<size_t>(
          samples_per_frame_);
      ++frame)
    {
      // XVF3800 6-channel map
      //
      // CH0 conference
      // CH1 ASR
      // CH2 raw microphone 0
      // CH3 raw microphone 1
      // CH4 raw microphone 2
      // CH5 raw microphone 3

      append_s16(
        conference,
        read_input_sample(
          input,
          frame,
          0));

      append_s16(
        asr,
        read_input_sample(
          input,
          frame,
          1));


      for (
        size_t channel = 2;
        channel < 6;
        ++channel)
      {
        append_s16(
          raw,
          read_input_sample(
            input,
            frame,
            channel));
      }
    }


    const auto stamp =
      now();


    conference_pub_->publish(
      make_audio_frame(
        stamp,
        1,
        std::move(conference)));

    asr_pub_->publish(
      make_audio_frame(
        stamp,
        1,
        std::move(asr)));

    raw_pub_->publish(
      make_audio_frame(
        stamp,
        4,
        std::move(raw)));
  }


  void capture_loop()
  {
    std::vector<uint8_t> buffer;


    while (
      running_.load() &&
      rclcpp::ok())
    {
      if (pcm_ == nullptr) {

        if (!open_pcm()) {
          std::this_thread::sleep_for(
            std::chrono::milliseconds(
              alsa_reconnect_delay_ms_));

          continue;
        }
      }


      if (!capture_frame(buffer)) {

        if (!running_.load()) {
          break;
        }

        RCLCPP_WARN(
          get_logger(),
          "ALSA capture lost; reconnecting");

        close_pcm();

        std::this_thread::sleep_for(
          std::chrono::milliseconds(
            alsa_reconnect_delay_ms_));

        continue;
      }


      publish_audio(buffer);
    }
  }


  // ======================================================
  // Virtual XVF3800 hardware backend
  // ======================================================

  void virtual_audio_callback()
  {
    ++virtual_audio_tick_count_;


    if (
      virtual_fault_mode_ ==
      "audio_disconnect")
    {
      return;
    }


    // Realistic slow/stale hardware:
    // normal = 50 Hz
    // stale = 50 / 25 = 2 Hz

    if (
      virtual_fault_mode_ ==
      "stale_audio" &&
      (virtual_audio_tick_count_ % 25U) != 0U)
    {
      return;
    }


    std::vector<uint8_t>
      simulated_usb_audio;


    simulated_usb_audio.reserve(
      static_cast<size_t>(
        samples_per_frame_) *
      6U *
      2U);


    constexpr double
      TWO_PI =
        6.28318530717958647692;


    for (
      size_t frame = 0;
      frame <
        static_cast<size_t>(
          samples_per_frame_);
      ++frame)
    {
      for (
        size_t channel = 0;
        channel < 6;
        ++channel)
      {
        int16_t sample = 0;


        if (
          virtual_fault_mode_ !=
          "zero_audio")
        {
          const double value =
            std::sin(
              virtual_phase_[channel]) *
            virtual_amplitude_ *
            32767.0;


          sample =
            static_cast<int16_t>(
              std::clamp(
                value,
                -32768.0,
                32767.0));
        }


        append_s16(
          simulated_usb_audio,
          sample);


        const double frequency =
          virtual_channel_frequencies_hz_[
            channel];


        virtual_phase_[channel] +=
          TWO_PI *
          frequency /
          static_cast<double>(
            sample_rate_);


        if (
          virtual_phase_[channel] >=
          TWO_PI)
        {
          virtual_phase_[channel] =
            std::fmod(
              virtual_phase_[channel],
              TWO_PI);
        }
      }
    }


    // IMPORTANT:
    //
    // This uses the SAME production deinterleave and
    // ROS publication function as real ALSA hardware.
    //
    // CH0 -> conference
    // CH1 -> ASR
    // CH2-5 -> raw[0-3]

    publish_audio(
      simulated_usb_audio);
  }


  void virtual_metadata_callback()
  {
    if (
      virtual_fault_mode_ ==
      "usb_disconnect")
    {
      return;
    }


    const auto stamp =
      now();


    const bool speech_detected =
      virtual_vad_;


    // ----------------------------------------------------
    // DoA
    // ----------------------------------------------------

    if (
      virtual_fault_mode_ !=
      "no_doa")
    {
      DirectionOfArrival doa;

      doa.header.stamp =
        stamp;

      doa.header.frame_id =
        frame_id_;


      if (
        virtual_fault_mode_ ==
        "invalid_doa")
      {
        doa.azimuth_deg =
          999.0F;

        doa.valid =
          false;
      }
      else
      {
        doa.azimuth_deg =
          static_cast<float>(
            normalize_degrees(
              virtual_doa_deg_));

        doa.valid =
          true;
      }


      doa.speech_detected =
        speech_detected;


      doa_pub_->publish(
        doa);
    }


    // ----------------------------------------------------
    // VAD
    // ----------------------------------------------------

    if (
      virtual_fault_mode_ !=
      "no_vad")
    {
      std_msgs::msg::Bool vad;

      vad.data =
        speech_detected;

      vad_pub_->publish(
        vad);
    }
  }


  // ======================================================
  // USB control
  // ======================================================

  static constexpr uint8_t
    CONTROL_SUCCESS = 0;

  static constexpr uint8_t
    SERVICER_COMMAND_RETRY = 64;

  static constexpr uint16_t
    AEC_RESID = 33;

  static constexpr uint16_t
    AEC_AZIMUTH_VALUES_CMD = 75;

  static constexpr uint16_t
    AEC_SPENERGY_VALUES_CMD = 80;


  bool open_usb()
  {
    if (usb_handle_ != nullptr) {
      return true;
    }


    usb_handle_ =
      libusb_open_device_with_vid_pid(
        usb_context_,
        static_cast<uint16_t>(
          usb_vid_),
        static_cast<uint16_t>(
          usb_pid_));


    if (usb_handle_ == nullptr) {

      const auto current =
        now();

      if (
        last_usb_missing_log_.nanoseconds() == 0 ||
        (current -
          last_usb_missing_log_).seconds() >=
          usb_reconnect_interval_sec_)
      {
        RCLCPP_WARN(
          get_logger(),
          "XVF3800 USB control %04x:%04x unavailable",
          usb_vid_,
          usb_pid_);

        last_usb_missing_log_ =
          current;
      }

      return false;
    }


    RCLCPP_INFO(
      get_logger(),
      "XVF3800 USB control connected");

    return true;
  }


  void close_usb()
  {
    if (usb_handle_ != nullptr) {
      libusb_close(
        usb_handle_);

      usb_handle_ =
        nullptr;
    }
  }


  bool read_four_floats(
    uint16_t resid,
    uint16_t cmdid,
    std::array<float, 4> & output)
  {
    if (usb_handle_ == nullptr) {
      return false;
    }


    constexpr int response_length =
      17;

    std::array<
      unsigned char,
      response_length>
      response{};


    const uint16_t value =
      static_cast<uint16_t>(
        0x80U | cmdid);


    for (
      int attempt = 0;
      attempt <
        usb_max_retry_count_;
      ++attempt)
    {
      const int transferred =
        libusb_control_transfer(
          usb_handle_,

          LIBUSB_ENDPOINT_IN |
          LIBUSB_REQUEST_TYPE_VENDOR |
          LIBUSB_RECIPIENT_DEVICE,

          0,

          value,
          resid,

          response.data(),
          static_cast<uint16_t>(
            response.size()),

          static_cast<unsigned int>(
            usb_timeout_ms_));


      if (transferred < 0) {

        RCLCPP_WARN(
          get_logger(),
          "XVF3800 USB read failed: %s",
          libusb_error_name(
            transferred));

        close_usb();

        return false;
      }


      if (transferred !=
          response_length)
      {
        RCLCPP_WARN(
          get_logger(),
          "XVF3800 USB response length=%d expected=%d",
          transferred,
          response_length);

        return false;
      }


      const uint8_t status =
        response[0];


      if (status ==
          SERVICER_COMMAND_RETRY)
      {
        std::this_thread::sleep_for(
          std::chrono::milliseconds(10));

        continue;
      }


      if (status !=
          CONTROL_SUCCESS)
      {
        RCLCPP_WARN(
          get_logger(),
          "XVF3800 control status 0x%02x "
          "RESID=%u CMDID=%u",
          status,
          resid,
          cmdid);

        return false;
      }


      for (
        size_t i = 0;
        i < 4;
        ++i)
      {
        float value_float = 0.0F;

        std::memcpy(
          &value_float,
          response.data() +
            1 +
            i * sizeof(float),
          sizeof(float));

        output[i] =
          value_float;
      }


      return true;
    }


    RCLCPP_WARN(
      get_logger(),
      "XVF3800 USB retry limit reached");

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


  void usb_poll_callback()
  {
    if (!usb_control_enabled_) {
      return;
    }


    if (!open_usb()) {
      return;
    }


    std::array<float, 4>
      azimuth_values{};

    std::array<float, 4>
      energy_values{};


    if (!read_four_floats(
        AEC_RESID,
        AEC_AZIMUTH_VALUES_CMD,
        azimuth_values))
    {
      return;
    }


    if (!read_four_floats(
        AEC_RESID,
        AEC_SPENERGY_VALUES_CMD,
        energy_values))
    {
      return;
    }


    // index 3 = auto-selected beam
    const double azimuth_rad =
      static_cast<double>(
        azimuth_values[3]);

    const double energy =
      static_cast<double>(
        energy_values[3]);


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


    const bool speech_detected =
      std::isfinite(energy) &&
      energy >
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


  // ======================================================
  // Configuration
  // ======================================================

  std::string
    backend_;

  std::string
    alsa_device_;

  std::string
    input_format_parameter_;

  std::string
    frame_id_;


  std::vector<double>
    virtual_channel_frequencies_hz_;

  double
    virtual_amplitude_;

  double
    virtual_doa_deg_;

  bool
    virtual_vad_;

  std::string
    virtual_fault_mode_;


  int sample_rate_;
  int input_channels_;
  int samples_per_frame_;
  int s32_to_s16_shift_bits_;
  int alsa_reconnect_delay_ms_;


  bool usb_control_enabled_;

  int usb_vid_;
  int usb_pid_;

  double usb_poll_rate_hz_;

  int usb_timeout_ms_;
  int usb_max_retry_count_;

  double usb_reconnect_interval_sec_;
  double speech_energy_threshold_;


  // ======================================================
  // ALSA state
  // ======================================================

  InputFormat
    input_format_{
      InputFormat::S16_LE};

  snd_pcm_format_t
    alsa_format_{
      SND_PCM_FORMAT_S16_LE};

  snd_pcm_t *
    pcm_{nullptr};

  std::mutex
    alsa_mutex_;

  std::atomic<bool>
    running_{false};

  std::thread
    capture_thread_;


  std::array<double, 6>
    virtual_phase_{};

  uint64_t
    virtual_audio_tick_count_{0};


  // ======================================================
  // USB state
  // ======================================================

  libusb_context *
    usb_context_{nullptr};

  libusb_device_handle *
    usb_handle_{nullptr};

  rclcpp::Time
    last_usb_missing_log_{
      0,
      0,
      RCL_ROS_TIME};


  // ======================================================
  // ROS
  // ======================================================

  rclcpp::Publisher<
    AudioFrame>::SharedPtr
    conference_pub_;

  rclcpp::Publisher<
    AudioFrame>::SharedPtr
    asr_pub_;

  rclcpp::Publisher<
    AudioFrame>::SharedPtr
    raw_pub_;

  rclcpp::Publisher<
    DirectionOfArrival>::SharedPtr
    doa_pub_;

  rclcpp::Publisher<
    std_msgs::msg::Bool>::SharedPtr
    vad_pub_;

  rclcpp::TimerBase::SharedPtr
    virtual_audio_timer_;

  rclcpp::TimerBase::SharedPtr
    virtual_metadata_timer_;

  rclcpp::TimerBase::SharedPtr
    usb_timer_;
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
      MicrophoneArrayBroadcaster>());

  rclcpp::shutdown();

  return 0;
}
