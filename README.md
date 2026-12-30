<p align="center">
  <img src="docs/blocnero-logo.svg" alt="BLOC NERO" width="320" />
</p>

# BLOC NERO (`BCN`)

**Privacy Proof-of-Work Cryptocurrency • RandomX (`rx/0`) from Block 1 • Mandatory Mixin ≥ 3 • LWMA-2**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-orange.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Algorithm: RandomX](https://img.shields.io/badge/PoW-RandomX%20(rx%2F0)-f26822.svg)](https://blocnero.com/#coin)
[![Pool: Official](https://img.shields.io/badge/Official%20Pool-1%25%20Fee-22c55e.svg)](https://blocnero.com/)
[![Discord](https://img.shields.io/badge/Discord-Community-5865F2.svg)](https://discord.gg/SDTnQbExd7)

## Ecosystem Screenshots

<p align="center">
  <img src="docs/blocnero_pool_hero.png" alt="Bloc Nero Official Pool & Explorer" width="820" />
</p>
<p align="center">
  <img src="docs/blocnero_coin_hub.png" alt="Bloc Nero Coin Hub & Architecture" width="820" />
</p>
<p align="center">
  <img src="docs/fantasyminer_cyber_gui.png" alt="FantasyMiner Cyber GUI & Telemetry" width="820" />
</p>

```text
  +========================================================================+
  |  BLOC NERO (BCN)  |  RandomX (rx/0)  |  Privacy Mixin >= 3  |  LWMA-2  |
  |  Supply: 50,000,000 BCN  |  Prefix: bcn19...  |  P2P 2182 / RPC 2186   |
  +========================================================================+
```

**Bloc Nero (`BCN`)** is a clean-launch CryptoNote privacy cryptocurrency engineered for fair CPU/GPU mining on **RandomX (`rx/0`)** from Block 1, responsive **LWMA-2** difficulty retargeting, mandatory ring-signature privacy (**mixin 3..10** from Block 1,000), and a complete cross-platform ecosystem (Full Node, Wallet RPC, Electron GUI Wallet, GUI Miner, and Official Stratum Pool + Explorer).

---

## Technical Specifications

| Parameter | Value |
|---|---|
| **Coin Name / Ticker** | **Bloc Nero** / **`BCN`** |
| **Address Prefix** | **`bcn19...`** (`99` chars standard) |
| **PoW Algorithm** | **RandomX (`rx/0`)** (active from Block 1) |
| **Privacy** | Ring Signatures (`mixin 0..10` for blocks `0..999`, mandatory `mixin 3..10` from Block `1,000`) |
| **Block Target / Difficulty** | `120` seconds / **LWMA-2** (`window = 60`) |
| **Block Maturity** | `60` blocks |
| **Max Supply / Precision** | `50,000,000.0000 BCN` (`4` decimal places, `10,000` atomic units) |
| **Initial Block Reward** | `~5.66 BCN` (`EMISSION_SPEED_FACTOR = 23`) |
| **Premine / Fair Launch** | **`0% Active Premine`** (single source of truth in `CryptoNoteConfig.h` & `Currency.cpp`, verifiable 2018 upstream BLOC genesis) |
| **Default Ports** | P2P `2182` • Daemon RPC `2186` • Wallet RPC `8170` |

---

## Official Pool, Explorer & Community

- **Official Pool, Coin Hub & Block Explorer:** https://blocnero.com/
- **Mining Room (Play & Earn):** https://room.blocnero.com/
- **Exchange (`BCN/USDT`):** https://market.korsh.org/trade/BCN_USDT
- **Official Discord:** https://discord.gg/SDTnQbExd7
- **Pool Fee & Payouts:** **`1%`** fee • Automatic payouts every minute (`>= 10.00 BCN`)
- **Stratum Mining Host:** `stratum.blocnero.com` *(legacy `blocuniversalpool.duckdns.org` remains 100% online for existing miners)*
  - Low CPU / Mobile: `stratum.blocnero.com:4444` (Diff `500`)
  - Desktop / CPU: `stratum.blocnero.com:6666` (Diff `20,000`)
  - GPU / High Rig: `stratum.blocnero.com:9999` (Diff `50,000`)
  - High Diff: `stratum.blocnero.com:5555` (Diff `3,000`)
  - **SOLO Mining (`2%` fee):** `stratum.blocnero.com:7777`
  - **MultiPool (`1%` fee):** `XMR` (`:4455`), `ZMR` (`:4456`), `CCX` (`:4457`), `ZEPH` (`:4458`), `PRL` (`:4459`)
  - **Party Squad Mode:** pass `-p party_YOURSQUAD` to share rewards with your squad

---

## Quick Start Mining

### 1. GUI Miner (`BLOCNERO-GUI-Miner`) or `FantasyMiner v5.0.0-ULTRA`
Download `BLOCNERO-GUI-Miner` from [Releases](https://github.com/BLOCNERO/BlocNero/releases) or [Fantasy Ultra Multi-Miner](https://github.com/BLOCNERO/Fantasy-Ultra-Multi-Miner/releases/tag/v5.0.0-ultra).

**Pool Mining (CPU + NVIDIA CUDA):**
```bash
fantasyminer -a rx/0 -o stratum.blocnero.com:6666 -u YOUR_BCN_WALLET_ADDRESS -p worker1 --huge-pages --cuda
```

**SOLO Daemon Mining (`0%` fee):**
```bash
fantasyminer --daemon --daemon-poll-interval=1000 -a rx/0 -o 127.0.0.1:2186 -u YOUR_BCN_WALLET_ADDRESS --huge-pages --cuda
```

---

## Suite Packages (`Windows x64` & `Linux x86_64`)

- **`BLOCNERO-v3.5.1.4`** — `BLOCNEROd` (Node Daemon), `BLOCNERO-service` (Wallet RPC), `BLOCNEROWallet` (CLI Wallet)
- **`BLOCNERO-Wallet-v3.6.0`** — Desktop Electron GUI Wallet with integrated miner & explorer links
- **`BLOCNERO-GUI-Miner-v3.5.1.4`** — Graphical Miner pre-configured for Bloc Nero (`rx/0`) with bundled `FantasyMiner`
- **`BLOCNERO-Mobile-Miner-v3.6.1.apk`** — Official Android Mobile Miner (`RandomX rx/0`, `--randomx-mode=light`, pre-configured for `blocuniversalpool.duckdns.org:4444`):
  - **Supported phones:** **Android 7.0+ (`minSdk 24`)**, universal APK with both **`arm64-v8a`** (modern 64-bit phones) and **`armeabi-v7a`** (older 32-bit phones / phone farms).

---

## Build from Source

### Linux (Ubuntu / Debian)
```bash
mkdir -p build-linux && cd build-linux
cmake -DCMAKE_BUILD_TYPE=Release ..
make -j$(nproc)
```

### Windows x64 (MSYS2 MinGW64 + Ninja)
```powershell
cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -B build-win64
ninja -C build-win64
```

---

## License
Released under the **GNU General Public License v3.0**. See [LICENSE](LICENSE).
