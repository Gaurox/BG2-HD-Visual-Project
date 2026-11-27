#pragma once
#include <chrono>
#include <cstddef>
#include <stdexcept>
#include <sstream>
#include <type_traits>
#include <utility>
#include <MinHook.h>

namespace iee::core {
    class HookStartupProfile {
      public:
        struct CallTotals {
            std::size_t count{};
            std::chrono::steady_clock::duration elapsed{};

            double milliseconds() const noexcept {
                return std::chrono::duration<double, std::milli>(elapsed).count();
            }
        };

        explicit HookStartupProfile(bool enabled) noexcept
            : previous_(active_) { active_ = enabled ? this : nullptr; }
        ~HookStartupProfile() { active_ = previous_; }
        HookStartupProfile(const HookStartupProfile &) = delete;
        HookStartupProfile &operator=(const HookStartupProfile &) = delete;

        template <class F>
        static MH_STATUS measure(CallTotals HookStartupProfile::*field, F call) {
            if (!active_) return call();
            auto& total = active_->*field;
            const auto start = std::chrono::steady_clock::now();
            const auto status = call();
            total.elapsed += std::chrono::steady_clock::now() - start;
            ++total.count;
            return status;
        }

        CallTotals create;
        CallTotals enable;
        CallTotals applyQueued;

      private:
        inline static thread_local HookStartupProfile* active_{};
        HookStartupProfile* previous_{};
    };

    class HookInit {
      public:
        HookInit() {
            const auto s = MH_Initialize();
            if (s != MH_OK && s != MH_ERROR_ALREADY_INITIALIZED)
                throw std::runtime_error("MinHook initialization failed");
        }

        ~HookInit() { MH_Uninitialize(); }

        HookInit(const HookInit &) = delete;

        HookInit &operator=(const HookInit &) = delete;
    };

    template <class T> class Hook {
        static_assert(std::is_pointer_v<T>, "T must be a function pointer");

      public:
        Hook() = default;

        Hook(void *target, void *detour) { create(target, detour); }

        void create(void *target, void *detour) {
            if (created_) return;
            const auto st = HookStartupProfile::measure(&HookStartupProfile::create, [&] {
                return MH_CreateHook(target, detour, reinterpret_cast<void **>(&original_));
            });
            if (st != MH_OK) {
                std::ostringstream message;
                message << "MH_CreateHook failed: " << MH_StatusToString(st)
                        << ", target=" << target << ", detour=" << detour;
                throw std::runtime_error(message.str());
            }
            target_ = target;
            created_ = true;
        }

        void enable() {
            if (!created_ || enabled_) return;
            const auto st = HookStartupProfile::measure(&HookStartupProfile::enable, [&] {
                return MH_EnableHook(target_);
            });
            if (st != MH_OK) throw std::runtime_error("MH_EnableHook failed");
            enabled_ = true;
        }

        // Queue several hooks and apply them with one MinHook thread-freeze
        // cycle. finish_queued_enable() must be called after MH_ApplyQueued,
        // including on a failed apply so teardown conservatively disables any
        // hook MinHook may have applied before reporting the failure.
        void queue_enable() {
            if (!created_ || enabled_ || enableQueued_) return;
            const auto st = MH_QueueEnableHook(target_);
            if (st != MH_OK) throw std::runtime_error("MH_QueueEnableHook failed");
            enableQueued_ = true;
        }

        void finish_queued_enable() noexcept {
            if (!enableQueued_) return;
            enabled_ = true;
            enableQueued_ = false;
        }

        bool disable() noexcept {
            if (!created_ || !enabled_) return true;
            const auto status = MH_DisableHook(target_);
            if (status != MH_OK && status != MH_ERROR_DISABLED) return false;
            enabled_ = false;
            return true;
        }

        bool remove() noexcept {
            if (!created_) return true;
            if (!disable()) return false;
            const auto status = MH_RemoveHook(target_);
            if (status != MH_OK && status != MH_ERROR_NOT_CREATED) return false;
            target_ = nullptr;
            original_ = nullptr;
            created_ = false;
            enabled_ = false;
            enableQueued_ = false;
            return true;
        }

        // Hook teardown is explicit. Static hook destructors run under the DLL
        // loader lock, where calling MinHook can deadlock.
        ~Hook() = default;

        T original() const noexcept { return original_; }

        Hook(const Hook &) = delete;

        Hook &operator=(const Hook &) = delete;

        Hook(Hook &&o) noexcept { *this = std::move(o); }

        Hook &operator=(Hook &&o) noexcept {
            if (this == &o) return *this;
            (void)remove();
            target_ = o.target_;
            o.target_ = nullptr;
            original_ = o.original_;
            o.original_ = nullptr;
            created_ = o.created_;
            o.created_ = false;
            enabled_ = o.enabled_;
            o.enabled_ = false;
            enableQueued_ = o.enableQueued_;
            o.enableQueued_ = false;
            return *this;
        }

      private:
        void *target_ = nullptr;
        T original_ = nullptr;
        bool created_ = false;
        bool enabled_ = false;
        bool enableQueued_ = false;
    };
} // namespace iee::core
