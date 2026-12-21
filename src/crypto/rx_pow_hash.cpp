// Copyright (c) 2026, BLOCNERO Developers
// Please see the included LICENSE file for more information.

#include "rx_pow_hash.h"
#include "randomx.h"

#include <cstring>
#include <mutex>
#include <stdexcept>

namespace Crypto {

namespace {

struct RxLightState {
    std::mutex mtx;
    randomx_cache* cache = nullptr;
    randomx_vm* vm = nullptr;
    uint8_t currentSeed[32] = {};
    bool seedInitialized = false;

    ~RxLightState() {
        if (vm) {
            randomx_destroy_vm(vm);
            vm = nullptr;
        }
        if (cache) {
            randomx_release_cache(cache);
            cache = nullptr;
        }
    }
};

RxLightState& getRxState() {
    static RxLightState state;
    return state;
}

} // namespace

void rx_slow_hash(const void* data, size_t length, const uint8_t* seedHash, void* outHash) {
    if (!seedHash || !outHash) {
        throw std::invalid_argument("rx_slow_hash: null seedHash or outHash");
    }

    RxLightState& state = getRxState();
    std::lock_guard<std::mutex> lock(state.mtx);

    if (!state.cache) {
        randomx_flags flags = randomx_get_flags();
        state.cache = randomx_alloc_cache(flags);
        if (!state.cache && (flags & RANDOMX_FLAG_JIT)) {
            flags = static_cast<randomx_flags>(flags & ~RANDOMX_FLAG_JIT);
            state.cache = randomx_alloc_cache(flags);
        }
        if (!state.cache) {
            flags = RANDOMX_FLAG_DEFAULT;
            state.cache = randomx_alloc_cache(flags);
        }
        if (!state.cache) {
            throw std::runtime_error("rx_slow_hash: failed to allocate RandomX cache");
        }

        randomx_init_cache(state.cache, seedHash, 32);
        std::memcpy(state.currentSeed, seedHash, 32);
        state.seedInitialized = true;

        state.vm = randomx_create_vm(flags, state.cache, nullptr);
        if (!state.vm && (flags & RANDOMX_FLAG_JIT)) {
            flags = static_cast<randomx_flags>(flags & ~RANDOMX_FLAG_JIT);
            state.vm = randomx_create_vm(flags, state.cache, nullptr);
        }
        if (!state.vm) {
            throw std::runtime_error("rx_slow_hash: failed to create RandomX VM");
        }
    } else if (!state.seedInitialized || std::memcmp(state.currentSeed, seedHash, 32) != 0) {
        randomx_init_cache(state.cache, seedHash, 32);
        std::memcpy(state.currentSeed, seedHash, 32);
        state.seedInitialized = true;
        randomx_vm_set_cache(state.vm, state.cache);
    }

    randomx_calculate_hash(state.vm, data, length, outHash);
}

} // namespace Crypto
