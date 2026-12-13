#pragma once
// Minimal model fixture for the three generated BSP translation units.
#include "Math/bbox.h"
#include "Collision/TopLevel/CollisionHit.h"
#include <stdexcept>
class UActor {};
class BspNode {
public:
 int CollisionBound=-1, Front=-1, Back=-1, Plane=-1, NumVertices=3, VertPool=0, Surf=-1;
 int NodeFlags=0;
 float PlaneX=0, PlaneY=0, PlaneZ=1, PlaneW=0;
};
enum { PF_NotSolid=8,NF_NotVisBlocking=4 };
struct BspVert { int Vertex; };
struct Surface { int PolyFlags=0; };
class UModel {
public:
 std::vector<int32_t> LeafHulls;
 std::vector<vec3> Points;
 std::vector<BspVert> Vertices;
 std::vector<Surface> Surfaces;
 std::vector<BspNode> Nodes;
};
