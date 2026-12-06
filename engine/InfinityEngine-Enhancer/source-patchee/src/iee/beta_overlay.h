#pragma once

#include <windows.h>

namespace iee::beta_overlay {
void before_present(HDC dc) noexcept;
void shutdown() noexcept;
} // namespace iee::beta_overlay
