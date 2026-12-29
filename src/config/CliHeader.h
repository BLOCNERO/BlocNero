// Copyright (c) 2018, The TurtleCoin Developers
// Copyright (c) 2026, The BLOCNERO Developers
//
// Please see the included LICENSE file for more information.

#pragma once

#include <sstream>
#include <config/CryptoNoteConfig.h>
#include <config/Ascii.h>
#include <version.h>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

namespace CryptoNote
{
  inline void initCliConsoleStyling()
  {
#ifdef _WIN32
    static bool initialized = false;
    if (!initialized) {
      initialized = true;
      SetConsoleOutputCP(CP_UTF8);
      HANDLE hOut = GetStdHandle(STD_OUTPUT_HANDLE);
      if (hOut != INVALID_HANDLE_VALUE && hOut != nullptr) {
        DWORD mode = 0;
        if (GetConsoleMode(hOut, &mode)) {
          SetConsoleMode(hOut, mode | 0x0004 /* ENABLE_VIRTUAL_TERMINAL_PROCESSING */);
        }
        CONSOLE_SCREEN_BUFFER_INFO csbi;
        if (GetConsoleScreenBufferInfo(hOut, &csbi)) {
          SHORT targetCols = csbi.dwSize.X < 106 ? 106 : csbi.dwSize.X;
          SHORT targetRows = csbi.dwSize.Y < 9999 ? 9999 : csbi.dwSize.Y;
          COORD newSize = { targetCols, targetRows };
          SetConsoleScreenBufferSize(hOut, newSize);
          SMALL_RECT winRect = { 0, 0, static_cast<SHORT>(targetCols - 1), 32 };
          SetConsoleWindowInfo(hOut, TRUE, &winRect);
        }
      }
    }
#endif
  }

  inline std::string getProjectCLIHeader()
  {
    initCliConsoleStyling();
    std::stringstream programHeader;
    programHeader << std::endl
      << asciiArt << std::endl
      << " BLOC NERO (BCN) NEURAL CORE v" << PROJECT_VERSION_LONG << "-NEURAL (RandomX rx/0 + ResMLP AI)" << std::endl
      << " Copyright (c) 2026, The BLOCNERO Developers (GNU GPL v3.0)" << std::endl
      << " Repo & Docs: " << CryptoNote::LICENSE_URL
      << std::endl << std::endl;

    return programHeader.str();
  }
}
