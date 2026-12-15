#include "pc61_framing.h"
#include "pc61_validate.h"
#include <cassert>
#include <cstdio>
using namespace NerfPC61;
int main(){assert(validate("ABCDEF","nerfarena")=="PC2iI53F");assert(validate("","nerfarena").empty());assert(validate("ABCDEF","other").empty());std::string q,s;assert(append(q,"abc\r",4));assert(!takeLine(q,s));assert(append(q,"\nxyz\n",5));assert(takeLine(q,s)&&s=="abc");assert(takeLine(q,s)&&s=="xyz");assert(q.empty());assert(append(q,"abcdef",6));assert(takeText(q,3)=="abc"&&q=="def");assert(!append(q,"",maxQueue));puts("B61 bounded TCP framing tests passed");}
