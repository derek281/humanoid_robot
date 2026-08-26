#include "encos_driver/socketcan.hpp"

#include <cerrno>
#include <cstring>

#include <fcntl.h>
#include <linux/can.h>
#include <linux/can/raw.h>
#include <linux/can/error.h>
#include <net/if.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <unistd.h>

namespace encos_driver
{
SocketCan::~SocketCan() { close(); }

bool SocketCan::open(const std::string & name, const std::vector<std::uint16_t> & ids, std::string & error)
{
  close();
  fd_ = ::socket(PF_CAN, SOCK_RAW, CAN_RAW);
  if (fd_ < 0) { error = "socket(PF_CAN): " + std::string(std::strerror(errno)); return false; }

  const int flags = ::fcntl(fd_, F_GETFL, 0);
  if (flags < 0 || ::fcntl(fd_, F_SETFL, flags | O_NONBLOCK) < 0) {
    error = "fcntl(O_NONBLOCK): " + std::string(std::strerror(errno)); close(); return false;
  }

  int recv_own = 0;
  (void)::setsockopt(fd_, SOL_CAN_RAW, CAN_RAW_RECV_OWN_MSGS, &recv_own, sizeof(recv_own));

  const can_err_mask_t err_mask = CAN_ERR_MASK;
  if (::setsockopt(fd_, SOL_CAN_RAW, CAN_RAW_ERR_FILTER, &err_mask, sizeof(err_mask)) < 0) {
    error = "setsockopt(CAN_RAW_ERR_FILTER): " + std::string(std::strerror(errno)); close(); return false;
  }

  if (!ids.empty()) {
    std::vector<can_filter> filters;
    filters.reserve(ids.size() + 1U);
    for (const auto id : ids) filters.push_back(can_filter{static_cast<canid_t>(id), CAN_SFF_MASK});
    filters.push_back(can_filter{static_cast<canid_t>(protocol::kSpecialCanId), CAN_SFF_MASK});
    if (::setsockopt(fd_, SOL_CAN_RAW, CAN_RAW_FILTER, filters.data(), static_cast<socklen_t>(filters.size() * sizeof(can_filter))) < 0) {
      error = "setsockopt(CAN_RAW_FILTER): " + std::string(std::strerror(errno)); close(); return false;
    }
  }

  ifreq ifr{};
  std::strncpy(ifr.ifr_name, name.c_str(), IFNAMSIZ - 1);
  if (::ioctl(fd_, SIOCGIFINDEX, &ifr) < 0) {
    error = "ioctl(SIOCGIFINDEX," + name + "): " + std::string(std::strerror(errno)); close(); return false;
  }
  sockaddr_can addr{}; addr.can_family = AF_CAN; addr.can_ifindex = ifr.ifr_ifindex;
  if (::bind(fd_, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) < 0) {
    error = "bind(" + name + "): " + std::string(std::strerror(errno)); close(); return false;
  }
  interface_name_ = name;
  return true;
}

void SocketCan::close() noexcept
{
  if (fd_ >= 0) { ::close(fd_); fd_ = -1; }
  interface_name_.clear();
}

bool SocketCan::send(const protocol::CanFrame & f, std::string & error)
{
  if (fd_ < 0) { error = "CAN socket not open"; return false; }
  if (f.can_id > CAN_SFF_MASK || f.length > 8U || f.is_extended || f.is_remote_request || f.is_error_frame) {
    error = "invalid Classical CAN frame"; return false;
  }
  can_frame raw{}; raw.can_id = f.can_id; raw.can_dlc = f.length;
  std::memcpy(raw.data, f.data.data(), f.length);
  const auto n = ::write(fd_, &raw, sizeof(raw));
  if (n != static_cast<ssize_t>(sizeof(raw))) {
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) { error = "CAN TX queue full"; }
    else { error = "CAN write: " + std::string(std::strerror(errno)); }
    return false;
  }
  return true;
}

bool SocketCan::receive(protocol::CanFrame & out, bool & received, std::string & error)
{
  received = false;
  if (fd_ < 0) { error = "CAN socket not open"; return false; }
  can_frame raw{};
  const auto n = ::read(fd_, &raw, sizeof(raw));
  if (n < 0) {
    if (errno == EAGAIN || errno == EWOULDBLOCK) return true;
    error = "CAN read: " + std::string(std::strerror(errno)); return false;
  }
  if (n != static_cast<ssize_t>(sizeof(raw))) { error = "short CAN read"; return false; }
  out = {};
  out.is_extended = (raw.can_id & CAN_EFF_FLAG) != 0U;
  out.is_remote_request = (raw.can_id & CAN_RTR_FLAG) != 0U;
  out.is_error_frame = (raw.can_id & CAN_ERR_FLAG) != 0U;
  out.is_bus_off_error = out.is_error_frame && ((raw.can_id & CAN_ERR_BUSOFF) != 0U);
  out.can_id = static_cast<std::uint16_t>(raw.can_id & CAN_SFF_MASK);
  out.length = raw.can_dlc > 8U ? 8U : raw.can_dlc;
  std::memcpy(out.data.data(), raw.data, out.length);
  received = true;
  return true;
}
}  // namespace encos_driver
