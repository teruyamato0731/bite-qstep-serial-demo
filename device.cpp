#include <array>
#include <bite/bite.hpp>
#include <cobs.h>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <qstep/qstep.hpp>
#include <span>
#include <tuple>

struct Packet {
  std::uint8_t kind;
  std::uint16_t sequence;
  std::int16_t temperature_code;

  constexpr auto bite_fields(this auto& self) noexcept {
    return std::tie(self.kind, self.sequence, self.temperature_code);
  }
};

constexpr std::uint8_t request_kind = 1;
constexpr std::uint8_t response_kind = 2;
constexpr qstep::code_range<std::int16_t> codes{.min = -800, .max = 800};
constexpr auto temperature = qstep::make_scaled<std::int16_t>(0.125, 0.0, codes);
static_assert(temperature.has_value());
constexpr std::size_t payload_size = bite::fixed_encoded_size_v<Packet>;
static_assert(payload_size == 5);
constexpr std::size_t frame_size = COBS_ENCODE_DST_BUF_LEN_MAX(payload_size);

auto respond(std::span<const std::byte> frame) -> bool {
  std::array<std::byte, payload_size> payload{};
  const auto decoded = cobs_decode(payload.data(), payload.size(), frame.data(), frame.size());
  if (decoded.status != COBS_DECODE_OK || decoded.out_len != payload.size()) {
    return true; // Ignore malformed frames, not a transport failure.
  }
  const auto request = bite::decode<Packet>(payload);
  if (!request || request->kind != request_kind) {
    return true;
  }
  const auto target = temperature->dequantize(request->temperature_code);
  if (!target) {
    return true;
  }
  // Deliberately fake a sensor: no hardware or actuator is controlled.
  const double measured_temperature = 0.9 * *target + 0.2;
  const auto code = temperature->quantize(measured_temperature);
  if (!code) {
    return true;
  }
  const Packet response{response_kind, request->sequence, *code};
  const auto encoded = bite::encode(response, payload);
  if (!encoded || *encoded != payload.size()) {
    return false;
  }
  std::array<std::byte, frame_size + 1> wire{};
  const auto stuffed = cobs_encode(wire.data(), frame_size, payload.data(), payload.size());
  if (stuffed.status != COBS_ENCODE_OK || stuffed.out_len > frame_size) {
    return false;
  }
  wire[stuffed.out_len] = std::byte{0};
  return std::fwrite(wire.data(), 1, stuffed.out_len + 1, stdout) == stuffed.out_len + 1
      && std::fflush(stdout) == 0;
}

int main() {
  std::array<std::byte, frame_size> frame{};
  std::size_t size = 0;
  bool discard = false;
  for (int byte; (byte = std::fgetc(stdin)) != EOF;) {
    if (byte == 0) {
      if (!discard && size != 0 && !respond(std::span{frame}.first(size))) {
        return 1;
      }
      size = 0;
      discard = false;
    } else if (!discard) {
      if (size == frame.size()) {
        discard = true;
      } else {
        frame[size++] = static_cast<std::byte>(byte);
      }
    }
  }
  return std::ferror(stdin) ? 1 : 0;
}
