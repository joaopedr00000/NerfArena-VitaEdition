#pragma once

#include <cstddef>
#include <cstdint>
#include <new>

// Owned by the loaded UFunction. Only indices into its immutable Properties
// list are retained. A nonstandard layout keeps the engine's original scans.
struct NerfVmDispatch
{
    int8_t count = -1;
    int8_t result = -1;
    uint8_t firstCopy = 0;
    uint8_t requiredOut = 0;

    bool Ready() const { return count >= 0; }

    template<class Properties>
    static NerfVmDispatch Inspect(const Properties& properties)
    {
        NerfVmDispatch plan;
        plan.count = 0;
        bool locals = false;
        for (auto* prop : properties)
        {
            using Flags = decltype(prop->PropFlags);
            const auto flags = prop->PropFlags;
            const bool returns = AllFlags(flags, Flags::ReturnParm);
            if (!AllFlags(flags, Flags::Parm))
            {
                if (returns) return {};
                locals = true;
                continue;
            }
            // The evaluator has eight slots. Parameters must be a prefix,
            // with a single return parameter at the end if present.
            if (locals || plan.result >= 0 || plan.count >= 8) return {};
            const bool out = AllFlags(flags, Flags::OutParm);
            if (returns)
                plan.result = plan.count;
            else if (out && !AllFlags(flags, Flags::OptionalParm))
                plan.requiredOut |= 1u << plan.count;
            if (!returns && !out && plan.firstCopy == plan.count)
                ++plan.firstCopy;
            ++plan.count;
        }
        return plan;
    }

    // Native frame slots are already constructed. Keep omitted arguments
    // distinct from explicitly supplied None for required out parameters.
    template<class Value, class Args, class Properties>
    int BindNative(Value* dst, const Args& args, const Properties& properties) const
    {
        const int inputs=result>=0 ? result : count;
        using Type=decltype(dst[0].GetType());
        for (int i=0;i<inputs;++i) {
            if (std::size_t(i)>=args.size()) dst[i]=Value::NothingValue();
            else if ((requiredOut & (1u<<i)) && args[i].GetType()==Type::Nothing)
                dst[i]=Value::DefaultValue(properties[i]);
            else dst[i]=args[i];
        }
        if (result>=0) dst[result]=Value::PropertyValue(properties[result]);
        return result;
    }

    // Called after evaluating the supplied args in order. As in VitaFastEval,
    // a supplied None for a required out parameter gets a temporary, whereas
    // a missing trailing argument stays Nothing. 'made' drives the RAII guard.
    template<class Value, class Properties>
    void FinishOperator(Value* args, int& made, const Properties& properties) const
    {
        if (requiredOut)
        {
            using Type = decltype(args[0].GetType());
            for (int i = 0; i < made; ++i)
                if ((requiredOut & (1u << i)) && args[i].GetType() == Type::Nothing)
                    args[i] = Value::DefaultValue(properties[i]);
        }
        const int inputs = result >= 0 ? result : count;
        while (made < inputs)
        {
            new (args + made) Value(Value::NothingValue());
            ++made;
        }
        if (result >= 0)
        {
            new (args + made) Value(Value::PropertyValue(properties[result]));
            ++made;
        }
    }
};

// EntryLevel and the current map both tick. Keep index progress on each
// ULevel so alternating between them never invalidates AllActors by itself.
// Spawn appends and Destroy leaves a null until this post-tick pass.
struct NerfActorSlots
{
    std::size_t indexed = 0;
    bool initialized = false;

    template<class Actors>
    bool Compact(Actors& actors)
    {
        const auto size = actors.size();
        std::size_t hole = 0;
        while (hole < size && actors[hole]) ++hole;
        const bool rebuild = !initialized || indexed > size;
        const auto start = rebuild ? 0 : indexed;
        for (std::size_t i = start; i < hole; ++i)
            actors[i]->Index = static_cast<int>(i);
        auto write = hole;
        if (hole < size)
        {
            for (auto read = hole + 1; read < size; ++read)
            {
                auto* actor = actors[read];
                if (!actor) continue;
                actor->Index = static_cast<int>(write);
                actors[write++] = actor;
            }
            actors.resize(write);
        }
        indexed = write;
        initialized = true;
        return rebuild || hole < size;
    }
};
