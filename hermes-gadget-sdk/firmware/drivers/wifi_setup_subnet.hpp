#pragma once
#include <cstdint>
namespace hg {
// IPv4 values are host-order. Two CIDR networks overlap if their common
// prefix matches; compare both masks so a station /32 inside our /24 is caught.
constexpr bool setup_subnets_overlap(uint32_t a, uint32_t amask, uint32_t b, uint32_t bmask) {
  const uint32_t common = amask & bmask;
  return (a & common) == (b & common);
}
constexpr uint32_t wifi_setup_address(uint32_t station, uint32_t mask) {
  constexpr uint32_t candidates[] = {0xc0a80401, 0xc0a83201, 0xac1fef01, 0x0afeef01};
  for (uint32_t candidate : candidates)
    if (!station || !setup_subnets_overlap(station, mask, candidate, 0xffffff00)) return candidate;
  return 0;
}
}
