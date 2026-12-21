// Copyright (c) 2012-2017, The CryptoNote developers, The Bytecoin developers
//
// This file is part of Bytecoin.
//
// Bytecoin is free software: you can redistribute it and/or modify
// it under the terms of the GNU Lesser General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// Bytecoin is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU Lesser General Public License for more details.
//
// You should have received a copy of the GNU Lesser General Public License
// along with Bytecoin.  If not, see <http://www.gnu.org/licenses/>.

#include "ConsoleTools.h"

#include <iostream>
#include <stdio.h>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <Windows.h>
#include <io.h>
#else
#include <unistd.h>
#endif

namespace Common { namespace Console {

namespace {
bool enableVirtualTerminal() {
#ifdef _WIN32
  static bool checked = false;
  static bool vtEnabled = false;
  if (!checked) {
    checked = true;
    SetConsoleOutputCP(CP_UTF8);
    HANDLE hOut = GetStdHandle(STD_OUTPUT_HANDLE);
    if (hOut != INVALID_HANDLE_VALUE && hOut != nullptr) {
      DWORD mode = 0;
      if (GetConsoleMode(hOut, &mode)) {
        if ((mode & 0x0004 /* ENABLE_VIRTUAL_TERMINAL_PROCESSING */) != 0) {
          vtEnabled = true;
        } else if (SetConsoleMode(hOut, mode | 0x0004)) {
          vtEnabled = true;
        }
      }
    }
  }
  return vtEnabled;
#else
  return true;
#endif
}
} // namespace

bool isConsoleTty() {
#if defined(WIN32)
  static bool istty = 0 != _isatty(_fileno(stdout));
#else
  static bool istty = 0 != isatty(fileno(stdout));
#endif
  return istty;
}

void setTextColor(Color color) {
  if (!isConsoleTty()) {
    return;
  }

  if (color > Color::BrightMagenta) {
    color = Color::Default;
  }

  // BLOCNERO signature terminal palette: obsidian background, crisp white text,
  // dark red-orange accents (#d64912 / #f26822), and high-contrast status tones.
  if (enableVirtualTerminal()) {
    static const char* ansiColors[] = {
      // Default
      "\033[0m",
      // Base tones (legacy Blue/Cyan/Magenta mapped to BLOCNERO ember/amber)
      "\033[38;2;214;73;18m",    // Blue -> Deep Red-Orange (#d64912)
      "\033[38;2;52;211;153m",   // Green -> Emerald (#34d399)
      "\033[38;2;239;68;68m",    // Red -> Alert Red (#ef4444)
      "\033[38;2;242;104;34m",   // Yellow -> BLOCNERO Ember (#f26822)
      "\033[38;2;226;232;240m",  // White -> Crisp Silver-White (#e2e8f0)
      "\033[38;2;245;158;11m",   // Cyan -> Warm Amber (#f59e0b)
      "\033[38;2;251;146;60m",   // Magenta -> Soft Ember (#fb923c)
      // Bright tones
      "\033[1;38;2;242;104;34m", // BrightBlue -> Bold BLOCNERO Ember (#f26822)
      "\033[1;38;2;74;222;128m", // BrightGreen -> Bold Bright Emerald (#4ade80)
      "\033[1;38;2;248;113;113m",// BrightRed -> Bold Light Red (#f87171)
      "\033[1;38;2;251;191;36m", // BrightYellow -> Bold Gold Amber (#fbbf24)
      "\033[1;97m",              // BrightWhite -> Bold Pure White (#ffffff)
      "\033[1;38;2;255;138;76m", // BrightCyan -> Bold Light Ember (#ff8a4c)
      "\033[1;38;2;226;70;18m"   // BrightMagenta -> Bold Crimson-Orange (#e24612)
    };
    std::cout << ansiColors[static_cast<uint64_t>(color)];
    return;
  }

#ifdef _WIN32
  static WORD winColors[] = {
    FOREGROUND_RED | FOREGROUND_GREEN | FOREGROUND_BLUE,
    FOREGROUND_RED,
    FOREGROUND_GREEN,
    FOREGROUND_RED,
    FOREGROUND_RED | FOREGROUND_GREEN,
    FOREGROUND_RED | FOREGROUND_GREEN | FOREGROUND_BLUE,
    FOREGROUND_RED | FOREGROUND_GREEN,
    FOREGROUND_RED | FOREGROUND_INTENSITY,
    FOREGROUND_RED | FOREGROUND_INTENSITY,
    FOREGROUND_GREEN | FOREGROUND_INTENSITY,
    FOREGROUND_RED | FOREGROUND_INTENSITY,
    FOREGROUND_RED | FOREGROUND_GREEN | FOREGROUND_INTENSITY,
    FOREGROUND_RED | FOREGROUND_GREEN | FOREGROUND_BLUE | FOREGROUND_INTENSITY,
    FOREGROUND_RED | FOREGROUND_GREEN | FOREGROUND_INTENSITY,
    FOREGROUND_RED | FOREGROUND_INTENSITY
  };

  SetConsoleTextAttribute(GetStdHandle(STD_OUTPUT_HANDLE), winColors[static_cast<uint64_t>(color)]);
#endif
}

}}
