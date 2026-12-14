#include "vm_dispatch.h"
#include <cassert>
#include <cstdio>
#include <vector>

namespace
{
enum class Flags { Local = 0, Parm = 1, ReturnParm = 2, OutParm = 4, OptionalParm = 8 };
Flags operator|(Flags a, Flags b) { return Flags(int(a) | int(b)); }
bool AllFlags(Flags f, Flags mask) { return (int(f) & int(mask)) == int(mask); }

struct Property
{
    Flags PropFlags;
    int index;
};

struct Value
{
    enum class Type { Nothing, Supplied, Default, Return };
    Type type;
    int index;
    Type GetType() const { return type; }
    static Value DefaultValue(Property* p) { return {Type::Default, p->index}; }
    static Value PropertyValue(Property* p) { return {Type::Return, p->index}; }
    static Value NothingValue() { return {Type::Nothing, -1}; }
};

using Properties = std::vector<Property*>;

void compare(const Properties& props, int supplied, unsigned none)
{
    const auto plan = NerfVmDispatch::Inspect(props);
    assert(plan.Ready());
    Value expected[8]{};
    int count = 0, result = -1, firstCopy = -1;
    auto argument = [&](int i) {
        if (i >= supplied || (none & (1u << i))) return Value::NothingValue();
        return Value{Value::Type::Supplied, i};
    };
    // Reference property scans in B38 Frame.cpp and VitaFastEval.inc.
    for (auto* prop : props)
    {
        const auto flags = prop->PropFlags;
        if (!AllFlags(flags, Flags::Parm)) continue;
        const bool out = AllFlags(flags, Flags::OutParm);
        const bool ret = AllFlags(flags, Flags::ReturnParm);
        if (firstCopy < 0 && (out || ret)) firstCopy = count;
        if (ret)
        {
            result = count;
            expected[count] = Value::PropertyValue(prop);
        }
        else
        {
            expected[count] = argument(count);
            if (count < supplied && expected[count].GetType() == Value::Type::Nothing &&
                out && !AllFlags(flags, Flags::OptionalParm))
                expected[count] = Value::DefaultValue(prop);
        }
        ++count;
    }
    assert(plan.count == count && plan.result == result);
    assert(plan.firstCopy == (firstCopy < 0 ? count : firstCopy));
    Value args[8]{};
    for (int i = 0; i < supplied; ++i) args[i] = argument(i);
    Value native[8]{};
    std::vector<Value> input(args,args+supplied);
    assert(plan.BindNative(native,input,props)==result);
    for (int i=0;i<count;++i)
        assert(native[i].type==expected[i].type && native[i].index==expected[i].index);
    int made = supplied;
    plan.FinishOperator(args, made, props);
    assert(made == count);
    for (int i = 0; i < made; ++i)
        assert(args[i].type == expected[i].type && args[i].index == expected[i].index);
}
}

void testActors()
{
    struct Actor { int Index = -1; };
    for (unsigned holes = 0; holes < 256; ++holes)
    {
        Actor storage[9], entryActor;
        std::vector<Actor*> actors, entry{&entryActor}, expected;
        actors.reserve(9);
        for (int i = 0; i < 8; ++i) actors.push_back(&storage[i]);
        NerfActorSlots level, entryLevel;
        assert(entryLevel.Compact(entry) && level.Compact(actors));
        assert(!entryLevel.Compact(entry) && !level.Compact(actors));
        for (int i = 0; i < 8; ++i)
        {
            if (holes & (1u << i)) actors[i] = nullptr;
            else expected.push_back(actors[i]);
        }
        assert(level.Compact(actors) == (holes != 0));
        assert(actors == expected);
        actors.push_back(&storage[8]);
        assert(!level.Compact(actors));
        for (std::size_t i = 0; i < actors.size(); ++i)
            assert(actors[i]->Index == static_cast<int>(i));
        assert(!entryLevel.Compact(entry) && entryActor.Index == 0);
    }
}

int main()
{
    testActors();
    const auto input = Flags::Parm, out = input | Flags::OutParm;
    const auto ret = out | Flags::ReturnParm;
    Property local{Flags::Local, 0}, param{input, 1}, result{ret, 2}, bad{Flags::ReturnParm, 3};
    for (const auto& invalid : {Properties{&local, &param}, Properties{&result, &param},
             Properties{&result, &result}, Properties{&bad}, Properties(9, &param)})
    {
        const auto rejected = NerfVmDispatch::Inspect(invalid);
        assert(!rejected.Ready() && rejected.firstCopy == 0);
    }
    unsigned cases = 0;
    for (int inputs = 0; inputs <= 8; ++inputs)
    {
        for (int retCount = 0; retCount <= 1 && inputs + retCount <= 8; ++retCount)
        {
            for (int selected = -1; selected < inputs; ++selected)
            {
                Property storage[8]{};
                Properties props;
                for (int i = 0; i < inputs; ++i)
                {
                    const auto flags = i == selected ? out : (i % 2 ? out | Flags::OptionalParm : input);
                    storage[i] = {flags, i};
                    props.push_back(&storage[i]);
                }
                if (retCount) props.push_back(&result);
                props.push_back(&local);
                for (int supplied = 0; supplied <= inputs; ++supplied)
                    for (unsigned none = 0; none < (1u << supplied); ++none)
                    {
                        compare(props, supplied, none);
                        ++cases;
                    }
            }
        }
    }
    std::printf("VM dispatch: %u argument cases matched, 5 irregular signatures rejected.\n", cases);
}
