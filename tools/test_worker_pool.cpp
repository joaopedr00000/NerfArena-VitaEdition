// Compile against the prepared VitaJobs.h. Run each configuration in a
// fresh process because the port caches the settings at startup.
#include "VitaJobs.h"
#include <cassert>
#include <cstdio>

using namespace VitaJobs;

static void Await(const std::atomic<unsigned>& counter, unsigned target) {
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(5);
    while (counter.load() < target) {
        assert(std::chrono::steady_clock::now() < deadline);
        std::this_thread::yield();
    }
}

struct Batch {
    static constexpr int Size = 256;
    std::atomic<unsigned> hits[Size]{};
    int input[Size]{}, output[Size]{};
    std::atomic<unsigned> entered{0}, release{0};

    static void Job(void* ctx, int i) {
        assert(i >= 0 && i < Size);
        auto& batch = *static_cast<Batch*>(ctx);
        assert(batch.hits[i].fetch_add(1) == 0);
        batch.output[i] = batch.input[i] + 1;
    }

    static void HoldFirstTwo(void* ctx, int i) {
        auto& batch = *static_cast<Batch*>(ctx);
        if (i < 2) {
            ++batch.entered;
            Await(batch.release, 1);
        }
        Job(ctx, i);
    }

    void Check(int count) const {
        for (int i = 0; i < Size; ++i) {
            assert(hits[i].load() == unsigned(i < count));
            assert(output[i] == (i < count ? input[i] + 1 : 0));
        }
    }
};

// Hold both workers inside callbacks so the number of pending notifications
// is deterministic regardless of how the host schedules worker threads.
static unsigned CheckWakeCount() {
    Batch batch;
    assert(BeginStream(Batch::HoldFirstTwo, &batch));
    const unsigned signals = wakeSignals, saved = wakesSaved;
    Publish(2);
    Await(batch.entered, 2);
    for (int i = 2; i < Batch::Size; ++i) {
        batch.input[i] = i;
        Publish(i + 1);
    }
    const unsigned sent = wakeSignals - signals;
    assert(sent == (coalesce ? 4u : 2u * (Batch::Size - 1)));
    assert(wakesSaved - saved == (coalesce ? Batch::Size - 4u : 0u));
    batch.release = 1;
    FinishAsync();
    batch.Check(Batch::Size);
    return sent;
}

static void CheckJoin(bool sleep) {
    Batch batch;
    const unsigned before = parked;
    const auto callback = [](void* ctx, int i) {
        auto& batch = *static_cast<Batch*>(ctx);
        ++batch.entered;
        if (batchDone >= 0) {
            // Require the engine to enter its semaphore wait. Force a
            // timeout and a second wait before completing the callback.
            Await(HostKernel::semas[batchDone].timedWaits, 2);
        }
        sceKernelDelayThread(2000);
        Batch::Job(ctx, i);
    };
    assert(BeginAsync(callback, &batch, 1));
    Await(batch.entered, 1); // the worker claimed the only job
    FinishAsync();
    batch.Check(1);
    assert(parked - before == unsigned(sleep));
    assert(!waiting.load());
    assert(workUs[1] + workUs[2] > 0 || !timeJobs);
}

static void Stress() {
    for (int round = 0; round < 6000; ++round) {
        Batch batch;
        int count = 1 + (round * 37) % 97;
        switch (round % 3) {
        case 0:
            Run(Batch::Job, &batch, count);
            break;
        case 1:
            assert(BeginAsync(Batch::Job, &batch, count));
            FinishAsync();
            break;
        case 2:
            assert(BeginStream(Batch::Job, &batch));
            for (int i = 0; i < count; ++i) {
                batch.input[i] = round + i;
                Publish(i + 1);
            }
            FinishAsync();
            break;
        }
        batch.Check(count);
    }
}

static void CheckLanes() {
    if (!NativeLanes()) {
        assert(!BeginLane(RouteLane, Batch::Job, nullptr));
        return;
    }
    for (int i = 0; i < 500; ++i) {
        Batch route, world;
        assert(BeginLane(RouteLane, Batch::Job, &route));
        assert(!BeginLane(RouteLane, Batch::Job, &route));
        assert(BeginLane(WorldLane, Batch::Job, &world));
        assert(!BeginStream(Batch::Job, &route));
        FinishLane(WorldLane);
        FinishLane(RouteLane);
        route.Check(1);
        world.Check(1);
    }
}

int main() {
    const bool sleep = VitaConfigInt("job_sleep", 1) != 0;
    assert(Start());
    assert((batchDone >= 0) == sleep);
    assert(coalesce == (VitaConfigInt("job_coalesce", 1) != 0));
    assert(timeJobs == (VitaConfigInt("job_timing", 0) != 0));
    CheckJoin(sleep);
    const auto sent = CheckWakeCount();
    Stress();
    CheckLanes();
    HostKernel::Shutdown();
    assert(executed[1] > 0 && executed[2] > 0);
    assert(sleep ? (parked > 0 && parkUs > 0) : (parked == 0 && parkUs == 0));
    std::printf("6000 batches OK, lanes=%d, sleep=%d, coalesce=%d, 256 streamed jobs: %u signals\n",
                NativeLanes(), sleep, coalesce, sent);
}
