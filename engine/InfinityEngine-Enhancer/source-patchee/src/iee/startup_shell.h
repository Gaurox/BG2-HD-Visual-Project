#pragma once

// Startup duties formerly owned by the BG2HD-Splash.exe Steam shim (removed
// 2026-12-15: Defender Trojan:Win32/Bearfoos.B!ml). Baldur.exe is now a byte
// copy of the official InfinityLoader.exe; nothing here ships a new executable.
namespace iee::startup_shell {

// Returns false when another BG2EE instance already owns the game: the caller
// must stop initialization (the process then exits after focusing the other).
bool claim_single_instance() noexcept;

// Starts a detached worker: hides the loader console, shows the HD banner
// until the game window appears, decorates that window (icons, taskbar
// identity) and starts the beta crash watcher. Every step is best effort.
void start() noexcept;

} // namespace iee::startup_shell
