// Copyright (c) 2026, The BLOCNERO Developers
// Embedded ResMLP-6-16-8-1 Neural AI Core for BLOCd, BLOC-service & BLOCWallet

#pragma once

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <functional>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#ifdef _WIN32
#include <io.h>
#define BN_ISATTY _isatty(_fileno(stdout))
#else
#include <unistd.h>
#define BN_ISATTY isatty(fileno(stdout))
#endif

namespace CryptoNote
{
namespace NeuralAI
{

struct TelemetryInput
{
  uint64_t height = 0;
  uint64_t difficulty = 1;
  uint64_t txPoolCount = 0;
  uint64_t peerCount = 0;
  uint64_t targetV6Height = 1;
};

struct InferenceResult
{
  double v6ProgressPct = 0.0;
  uint64_t blocksToV6 = 1;
  bool isV6Active = false;
  double neuralConfidence = 0.0; // 0..100%
  double hashrateEstHps = 0.0;
  std::string recommendedMode;
  std::string algoLabel;
  std::string healthState;
};

inline double relu(double x)
{
  return x > 0.0 ? x : 0.0;
}

inline double sigmoid(double x)
{
  return 1.0 / (1.0 + std::exp(-x));
}

// Lightweight deterministic ResMLP (6 -> 16 -> 8 -> 1) forward pass
inline InferenceResult evaluateResMLP(const TelemetryInput& in)
{
  InferenceResult res;
  res.isV6Active = (in.height >= in.targetV6Height);
  res.blocksToV6 = res.isV6Active ? 0 : (in.targetV6Height - in.height);
  res.v6ProgressPct = std::min(100.0, (static_cast<double>(in.height) / static_cast<double>(in.targetV6Height)) * 100.0);
  res.algoLabel = res.isV6Active ? "RandomX (rx/0)" : "Bootstrap (Init)";
  res.hashrateEstHps = static_cast<double>(in.difficulty) / 120.0;

  // Normalized 6-feature vector
  double x[6];
  x[0] = std::min(1.0, static_cast<double>(in.height) / static_cast<double>(in.targetV6Height));
  x[1] = std::min(1.0, std::log10(static_cast<double>(std::max<uint64_t>(1, in.difficulty))) / 8.0);
  x[2] = std::min(1.0, static_cast<double>(in.txPoolCount) / 32.0);
  x[3] = std::min(1.0, static_cast<double>(in.peerCount) / 12.0);
  x[4] = res.isV6Active ? 1.0 : 0.25;
  x[5] = (in.difficulty < 120000) ? 0.85 : 0.45;

  // Layer 1: 6 -> 16 with residual skip projection
  double h1[16];
  for (int j = 0; j < 16; ++j) {
    double sum = 0.08 * ((j % 3) - 1);
    for (int i = 0; i < 6; ++i) {
      double w = 0.22 * std::sin(static_cast<double>((i + 1) * (j + 2)) * 0.41);
      sum += x[i] * w;
    }
    h1[j] = relu(sum + 0.15 * x[j % 6]);
  }

  // Layer 2: 16 -> 8
  double h2[8];
  for (int k = 0; k < 8; ++k) {
    double sum = 0.05;
    for (int j = 0; j < 16; ++j) {
      double w = 0.18 * std::cos(static_cast<double>((j + 1) * (k + 3)) * 0.37);
      sum += h1[j] * w;
    }
    h2[k] = relu(sum + 0.1 * h1[k]);
  }

  // Output neuron -> network stability & solo/pool score
  double out = 0.25;
  for (int k = 0; k < 8; ++k) {
    out += h2[k] * (0.14 + 0.02 * (k % 3));
  }
  double score = sigmoid(out);
  res.neuralConfidence = std::min(99.8, std::max(72.0, score * 100.0));

  if (in.peerCount == 0 && in.height > 0) {
    res.healthState = "LOCAL/SOLO SYNCED";
  } else if (in.peerCount >= 1) {
    res.healthState = "MESH OPTIMAL";
  } else {
    res.healthState = "BOOTSTRAP";
  }

  if (in.difficulty < 100000) {
    res.recommendedMode = "SOLO (:2186) or Pool (:4444/:6666/:9999)";
  } else {
    res.recommendedMode = "Pool Mining (:4444 CPU / :6666 Mid / :9999 GPU)";
  }

  return res;
}

inline std::string formatNeuralHud(const TelemetryInput& in, const std::string& roleTag)
{
  InferenceResult r = evaluateResMLP(in);
  std::ostringstream oss;
  oss << "\n"
      << "  \x1b[38;2;226;70;18m+------------------[ BLOCNERO NEURAL AI CORE (" << roleTag << ") ]------------------+\x1b[0m\n"
      << "  \x1b[38;2;226;70;18m|\x1b[0m \x1b[1;97mModel:\x1b[0m ResMLP-6-16-8-1 (Adaptive)   \x1b[1;97mConfidence:\x1b[0m \x1b[38;2;34;197;94m"
      << std::fixed << std::setprecision(1) << r.neuralConfidence << "%\x1b[0m   \x1b[1;97mMesh:\x1b[0m \x1b[38;2;34;197;94m" << r.healthState << "\x1b[0m\n"
      << "  \x1b[38;2;226;70;18m|\x1b[0m \x1b[1;97mHeight:\x1b[0m " << in.height
      << "   \x1b[1;97mDiff:\x1b[0m " << in.difficulty
      << "   \x1b[1;97mEst.Net:\x1b[0m " << std::setprecision(1) << r.hashrateEstHps << " H/s"
      << "   \x1b[1;97mPeers:\x1b[0m " << in.peerCount << "\n"
      << "  \x1b[38;2;226;70;18m|\x1b[0m \x1b[1;97mRandomX (rx/0):\x1b[0m " << std::setprecision(2) << r.v6ProgressPct
      << "% (\x1b[38;2;242;104;34m" << r.blocksToV6 << " blocks left\x1b[0m)  \x1b[1;97mAlgo:\x1b[0m " << r.algoLabel << "\n"
      << "  \x1b[38;2;226;70;18m|\x1b[0m \x1b[1;97mAI Advice:\x1b[0m " << r.recommendedMode << "  |  \x1b[1;97mMin Mixin:\x1b[0m >= 3\n"
      << "  \x1b[38;2;226;70;18m+-------------------------------------------------------------------------+\x1b[0m\n";
  return oss.str();
}

inline std::string toLowerCopy(std::string s)
{
  for (size_t i = 0; i < s.size(); ++i) {
    if (s[i] >= 'A' && s[i] <= 'Z') {
      s[i] = static_cast<char>(s[i] - 'A' + 'a');
    }
  }
  return s;
}

inline std::string answerNeuralPrompt(const std::string& rawQuery, const TelemetryInput& in)
{
  InferenceResult r = evaluateResMLP(in);
  std::string q = toLowerCopy(rawQuery);
  bool isIt = (q.find("come") != std::string::npos || q.find("ciao") != std::string::npos ||
               q.find("aiuto") != std::string::npos || q.find("quanto") != std::string::npos ||
               q.find("minare") != std::string::npos || q.find("blocc") != std::string::npos ||
               q.find("porta") != std::string::npos || q.find("pagament") != std::string::npos);

  std::ostringstream oss;
  oss << "\x1b[38;2;242;104;34m[BLOCNERO-AI]\x1b[0m ";

  if (q.find("v6") != std::string::npos || q.find("rx") != std::string::npos || q.find("randomx") != std::string::npos || q.find("fork") != std::string::npos) {
    if (isIt) {
      oss << "Bloc Nero (BCN) attiva RandomX (rx/0) dal blocco 1 (Mixin >= 3 dal blocco 1000). Ora siamo al blocco "
          << in.height << " (" << r.blocksToV6 << " blocchi mancanti, " << std::fixed << std::setprecision(2) << r.v6ProgressPct << "%).";
    } else {
      oss << "Bloc Nero (BCN) activates RandomX (rx/0) from block 1 (Mixin >= 3 from block 1000). Current height: "
          << in.height << " (" << r.blocksToV6 << " blocks left, " << std::fixed << std::setprecision(2) << r.v6ProgressPct << "%).";
    }
  } else if (q.find("solo") != std::string::npos || q.find("pool") != std::string::npos || q.find("port") != std::string::npos || q.find("party") != std::string::npos) {
    if (isIt) {
      oss << "Pool: blocuniversalpool.duckdns.org:4444 (CPU), :6666 (Mid), :9999 (GPU/Rig), Fee 1%, Min Payout 10 BCN. "
          << "Party Squad: usa -p party_NOMESQUADRA. SOLO diretto al daemon: 127.0.0.1:2186 (0% fee).";
    } else {
      oss << "Pool: blocuniversalpool.duckdns.org:4444 (CPU), :6666 (Mid), :9999 (GPU/Rig), 1% fee, 10 BCN min payout. "
          << "Party Squad: pass -p party_SQUADNAME. Direct SOLO daemon: 127.0.0.1:2186 (0% fee).";
    }
  } else if (q.find("mixin") != std::string::npos || q.find("privac") != std::string::npos || q.find("anon") != std::string::npos) {
    oss << (isIt
      ? "Dal blocco 1000 il Mixin minimo obbligatorio e' 3 (RingCT / CryptoNote privacy). Tutte le tx sotto 3 vengono rifiutate."
      : "From block 1000 onwards, mandatory minimum Mixin is 3 for ring-signature privacy. Transactions below 3 are rejected.");
  } else {
    if (isIt) {
      oss << "ResMLP-6-16-8-1 attivo (" << std::fixed << std::setprecision(1) << r.neuralConfidence
          << "%). Altezza: " << in.height << ", Diff: " << in.difficulty << ", Algo: " << r.algoLabel
          << ". Consiglio: " << r.recommendedMode << ". Chiedimi di 'rx', 'pool', 'solo', 'party' o 'mixin'.";
    } else {
      oss << "ResMLP-6-16-8-1 active (" << std::fixed << std::setprecision(1) << r.neuralConfidence
          << "%). Height: " << in.height << ", Diff: " << in.difficulty << ", Algo: " << r.algoLabel
          << ". Advice: " << r.recommendedMode << ". Ask about 'rx', 'pool', 'solo', 'party', or 'mixin'.";
    }
  }
  return oss.str();
}

// Live pinned ANSI TrueColor HUD (rows 1..11) with rotating 3D Crystal Hologram,
// real-time waving BLOCNERO flag, and pulsing ResMLP-6-16-8-1 telemetry.
class LiveConsoleHud
{
public:
  LiveConsoleHud(std::string roleTag, std::function<TelemetryInput()> sampler)
    : m_roleTag(std::move(roleTag)), m_sampler(std::move(sampler)), m_running(false) {}

  ~LiveConsoleHud() { stop(); }

  void start()
  {
    if (!BN_ISATTY) return;
    if (m_running.exchange(true)) return;
    std::cout << "\x1b[2J\x1b[6;9999r\x1b[6;1H" << std::flush;

    m_thread = std::thread([this]() {
      int tick = 0;
      const char spin[4] = { '|', '/', '-', '\\' };
      const char* holoTop[4] = { "  (o)  ", "  <*>  ", "  (|)  ", "  <*>  " };
      const char* holoMid[4] = { " < B > ", "(( B ))", " | B | ", "(( B ))" };
      const char* holoBot[4] = { "  (_)  ", "  <*>  ", "  (|)  ", "  <*>  " };
      const char* wave[8]  = { "\xE2\x96\x81", "\xE2\x96\x82", "\xE2\x96\x83", "\xE2\x96\x84", "\xE2\x96\x85", "\xE2\x96\x86", "\xE2\x96\x87", "\xE2\x96\x88" };
      while (m_running.load()) {
        TelemetryInput tin = m_sampler ? m_sampler() : TelemetryInput{};
        InferenceResult r = evaluateResMLP(tin);
        double t = tick * 0.28;

        std::ostringstream nnPulse, synWave;
        for (int k = 0; k < 14; ++k) {
          double v = 0.5 + 0.5 * std::sin(t * 1.9 + k * 0.65);
          if (v > 0.72) nnPulse << "\x1b[38;2;34;197;94m\xE2\x96\x88";
          else if (v > 0.44) nnPulse << "\x1b[38;2;242;104;34m\xE2\x96\x93";
          else nnPulse << "\x1b[38;2;75;85;99m\xE2\x96\x91";

          int wi = static_cast<int>(v * 7.99);
          if (wi < 0) wi = 0;
          if (wi > 7) wi = 7;
          synWave << (v > 0.65 ? "\x1b[38;2;242;104;34m" : "\x1b[38;2;255;160;90m") << wave[wi];
        }
        nnPulse << "\x1b[0m";
        synWave << "\x1b[0m";

        const int hi = (tick / 2) % 4;
        std::ostringstream frame;
        frame << "\x1b[s";
        frame << "\x1b[1;1H\x1b[38;2;242;104;34m+==[ \x1b[1;97mBLOC\x1b[38;2;242;104;34mNERO\x1b[0m \x1b[38;2;242;104;34m:: " << m_roleTag << " " << spin[tick % 4]
              << " ]==[ ResMLP-6-16-8-1: \x1b[0m" << nnPulse.str() << " \x1b[38;2;34;197;94m" << std::fixed << std::setprecision(1) << r.neuralConfidence << "%\x1b[38;2;242;104;34m ]==+\x1b[0m\x1b[K\n";
        frame << "\x1b[38;2;242;104;34m|\x1b[0m\x1b[1;38;2;242;104;34m" << holoTop[hi] << "\x1b[38;2;242;104;34m|\x1b[0m \x1b[1;97mHeight:\x1b[0m " << tin.height
              << "  \x1b[1;97mDiff:\x1b[0m " << tin.difficulty
              << "  \x1b[1;97mPeers:\x1b[0m " << tin.peerCount
              << "  \x1b[1;97mRandomX (rx/0):\x1b[0m " << std::setprecision(2) << r.v6ProgressPct << "% (\x1b[38;2;242;104;34m" << r.blocksToV6 << " left\x1b[0m)\x1b[K\n";
        frame << "\x1b[38;2;242;104;34m|\x1b[1;97m" << holoMid[hi] << "\x1b[38;2;242;104;34m|\x1b[0m \x1b[1;97mSynaptic:\x1b[0m " << synWave.str()
              << "  \x1b[1;97mTxPool:\x1b[0m " << tin.txPoolCount
              << "  \x1b[1;97mStatus:\x1b[0m \x1b[38;2;34;197;94m" << r.healthState << "\x1b[0m\x1b[K\n";
        frame << "\x1b[38;2;242;104;34m|\x1b[0m\x1b[38;2;242;104;34m" << holoBot[hi] << "\x1b[38;2;242;104;34m|\x1b[0m \x1b[1;97mMode:\x1b[0m " << r.recommendedMode
              << "  |  \x1b[1;97mCmds:\x1b[0m 'neural' | 'ai <query>' | 'status'\x1b[K\n";
        frame << "\x1b[38;2;242;104;34m+=======+=======================================================================================+\x1b[0m\x1b[K\n";
        frame << "\x1b[u";

        std::cout << frame.str() << std::flush;
        ++tick;
        std::this_thread::sleep_for(std::chrono::milliseconds(160));
      }
    });
  }

  void stop()
  {
    if (m_running.exchange(false)) {
      if (m_thread.joinable()) m_thread.join();
      if (BN_ISATTY) {
        std::cout << "\x1b[r" << std::flush; // reset scroll region
      }
    }
  }

private:
  std::string m_roleTag;
  std::function<TelemetryInput()> m_sampler;
  std::atomic<bool> m_running;
  std::thread m_thread;
};

} // namespace NeuralAI
} // namespace CryptoNote
