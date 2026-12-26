#pragma once

// Single game instance, window icons and taskbar identity. The banner and the loader console are handled by
// BG2HD-Splash.exe, which starts the loader.
namespace iee::startup_shell {

// Returns false when another BG2EE instance already owns the game: the caller
// must stop initialization (the process then exits after focusing the other).
bool claim_single_instance() noexcept;

// Starts a worker that waits for the game window, decorates it, then ends. Best effort.
void start() noexcept;

} // namespace iee::startup_shell
