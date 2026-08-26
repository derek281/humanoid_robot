#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "encos_driver/protocol.hpp"

namespace encos_driver
{
class SocketCan
{
public:
  SocketCan() = default;
  ~SocketCan();
  SocketCan(const SocketCan &) = delete;
  SocketCan & operator=(const SocketCan &) = delete;

  bool open(const std::string & interface_name, const std::vector<std::uint16_t> & accepted_ids, std::string & error);
  void close() noexcept;
  bool is_open() const noexcept { return fd_ >= 0; }
  bool send(const protocol::CanFrame & frame, std::string & error);
  bool receive(protocol::CanFrame & frame, bool & received, std::string & error);
  int native_fd() const noexcept { return fd_; }

private:
  int fd_{-1};
  std::string interface_name_;
};
}  // namespace encos_driver
