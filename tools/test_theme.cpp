// Selector keys must keep the declaration order in their upper 32 bits
// even on a 32-bit platform. Compile with the generated widget sources.
#include "theme_stylesheet_document.h"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <type_traits>

int main() {
    static_assert(std::is_same_v<decltype(ThemeSortedSelector::specificity), std::uint64_t>);
    ThemeStylesheetDocument doc("widget { width: 10px; }"
                                "button.blue { width: 11px; }"
                                "button.blue:hover { width: 12px; }");
    assert(doc.rulesets.size() == 3 && doc.selectors.size() == 3);
    for (std::size_t i = 0; i < doc.selectors.size(); ++i) {
        assert(doc.selectors[i].ruleset == &doc.rulesets[i]);
        assert((doc.selectors[i].specificity >> 32) == i);
    }
    std::puts("UI selector ordering and high bits passed");
}
