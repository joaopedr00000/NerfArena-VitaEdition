#include "Utils/UTF8Reader.h"
#include <cassert>
#include <random>

static void check(const std::string& input)
{
    UTF8Reader original(input.data(), input.size());
    UTF8Reader fast(input.data(), input.size());
    while (!original.is_end())
    {
        assert(!fast.is_end());
        assert(original.character() == fast.read());
        original.next();
        assert(original.position() == fast.position());
    }
    assert(fast.is_end());
}

int main()
{
    check("");
    check("Health 100 / Crosshair");
    for (int first = 0; first < 256; ++first)
    {
        check(std::string(1, char(first)));
        for (int second = 0; second < 256; ++second)
            check({char(first), char(second)});
    }
    std::mt19937 rng(73);
    for (int test = 0; test < 10000; ++test)
    {
        std::string input(rng() % 96, '\0');
        for (auto& byte : input) byte = char(rng() & 255);
        check(input);
    }
}
