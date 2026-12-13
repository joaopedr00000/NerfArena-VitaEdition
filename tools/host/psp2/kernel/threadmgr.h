#pragma once

// Host-only subset used by VitaJobs. Fixed slots don't move when the engine
// adds a semaphore while another thread is waiting. IDs have separate domains.
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>

using SceUID = int;
using SceSize = unsigned;
using SceUInt = unsigned;
using ThreadEntry = int (*)(SceSize, void*);

namespace HostKernel {
struct Semaphore {
    std::mutex mutex;
    std::condition_variable ready;
    int count = 0, maximum = 0;
    bool closed = false;
    std::atomic<unsigned> timedWaits{0};
};
inline Semaphore semas[8];
inline ThreadEntry entries[2];
inline std::thread workers[2];
inline int nextSema = 0, nextThread = 0;

inline void Shutdown() {
    for (auto& s : semas) {
        {
            std::lock_guard lock(s.mutex);
            s.closed = true;
        }
        s.ready.notify_all();
    }
    for (auto& t : workers)
        if (t.joinable()) t.join();
}
}

inline SceUID sceKernelCreateSema(const char*, int, int initial, int maximum, void*) {
    int id = HostKernel::nextSema++;
    assert(id < 8);
    auto& s = HostKernel::semas[id];
    s.count = initial;
    s.maximum = maximum;
    return id;
}

inline int sceKernelWaitSema(SceUID id, int count, SceUInt* timeout) {
    auto& s = HostKernel::semas[id];
    std::unique_lock lock(s.mutex);
    auto ready = [&] { return s.closed || s.count >= count; };
    if (timeout) {
        ++s.timedWaits;
        if (!s.ready.wait_for(lock, std::chrono::microseconds(*timeout), ready)) return -1;
    } else {
        s.ready.wait(lock, ready);
    }
    if (s.closed) return -1;
    s.count -= count;
    return 0;
}

inline int sceKernelSignalSema(SceUID id, int count) {
    auto& s = HostKernel::semas[id];
    {
        std::lock_guard lock(s.mutex);
        if (s.closed || s.count + count > s.maximum) return -1;
        s.count += count;
    }
    s.ready.notify_one();
    return 0;
}

inline SceUID sceKernelCreateThread(const char*, ThreadEntry entry, int, int, int, int, void*) {
    int id = HostKernel::nextThread++;
    assert(id < 2);
    HostKernel::entries[id] = entry;
    return id;
}

inline int sceKernelStartThread(SceUID id, SceSize bytes, const void* data) {
    assert(bytes == sizeof(int));
    int arg = *static_cast<const int*>(data);
    HostKernel::workers[id] = std::thread([=]() mutable {
        HostKernel::entries[id](bytes, &arg);
    });
    return 0;
}

inline void sceKernelDelayThread(unsigned us) {
    std::this_thread::sleep_for(std::chrono::microseconds(us));
}
