// Copyright (c) 2026, BLOCNERO Developers
// Please see the included LICENSE file for more information.

#pragma once

#include <cstddef>
#include <cstdint>

namespace Crypto {

inline uint32_t rx_seedheight(uint32_t height) {
    return (height <= 2048U + 64U) ? 0U : ((height - 64U - 1U) & ~2047U);
}

void rx_slow_hash(const void* data, size_t length, const uint8_t* seedHash, void* outHash);

} // namespace Crypto
