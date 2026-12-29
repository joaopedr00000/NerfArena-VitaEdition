"""Apply the free-ramp fix to a prepared B73 tree."""
from difflib import unified_diff
from pathlib import Path
import sys

tools = Path(__file__).resolve().parent
root = tools.parent / 'work/flipendo'
base = root if '--prepared' in sys.argv else root.parents[2] / 'B73-ajustes/work/flipendo'
actors = 'src/engine/SurrealEngine/Packages/Engine/Actors/UActor_Phys'
diff = []

def replace(s, before, after):
    assert s.count(before) == 1, before
    return s.replace(before, after)

def section(s, first, last, body):
    start = s.index(first)
    return s[:start] + body + s[s.index(last, start):]

def edit(file, apply):
    old = (base / file).read_text(encoding='utf8')
    new = apply(old)
    assert old != new
    target = root / file
    if target.read_text(encoding='utf8') != new:
        target.write_text(new, encoding='utf8')
    diff.extend(unified_diff(old.splitlines(True), new.splitlines(True), 'a/' + file, 'b/' + file))

def walking(s):
    s = section(s, '    const bool slide71=', '\n\n\tVelocity().z', '''    const bool onRamp = chute70 && (Region().ZoneNumber == 4 || zone->ZoneGroundFriction() == 0.f);
    // Use the player's acceleration even on the ramp. Let momentum carry over
    // the end of the ramp without choosing a heading for the player.
    const float friction = zone->ZoneGroundFriction();
    const float speedLimit = onRamp ? std::max(maxSpeed, std::min(cap70, length(Velocity()))) : maxSpeed;
    ApplyMovementAcceleration(elapsed, accelRate, friction, speedLimit);''')
    s = replace(s, '''    const float incoming71=Velocity().y;
    RecomputeVelocityFromDisplacement(elapsed);
    if(slide71 && Velocity().y>0.f)Velocity().y=std::max(Velocity().y,incoming71);
''', '\tRecomputeVelocityFromDisplacement(elapsed);\n')
    return s.replace('if(slide71 &&', 'if(onRamp &&')

def falling(s):
    s = replace(s, '    static const float cap70=float(std::clamp(VitaConfigInt("slide_speed",1200),500,2000));\n', '')
    s = replace(s, '\tfloat groundSpeed = 0.0f;', '''\tfloat groundSpeed = 0.0f;
    const bool onRamp = chute70 && (Region().ZoneNumber == 4 || zone->ZoneGroundFriction() == 0.f);''')
    s = replace(s, '\t\tfloat accel = length(acceleration);', '''        if (onRamp && slide59.recent()) maxAccel = pawn->AccelRate();
\t\tfloat accel = length(acceleration);''')
    s = section(s, '\tconst bool ramp70=', ' (pawn && curSpeedSquared', '''    const bool ramp70 = onRamp && velocity.z <= 0.f;
    if''')
    s = replace(s, 'if (ramp70 || dot(moveDelta, alignedDelta) >= 0.0f)', 'if (dot(moveDelta, alignedDelta) >= 0.0f)')
    s = section(s, '                        if(glide71 && slope62.z', '                        hit = TryMove(alignedDelta);', '')
    s = section(s, '                        // Spend the unused time', '                        if (hit.Fraction < 1.0f && hit.Normal.z > 0.7071f)', '''                        // Project onto the crease without imposing a direction.
                        if(glide71 && hit.Actor==Level() && hit.Fraction<1.f && hit.Normal.z<.7071f){
                            const vec3 second=hit.Normal;
                            const vec3 edge=cross(slope62,second);
                            const float left=1.f-hit.Fraction;
                            const vec3 remaining=NerfGameplay::remainingAlongEdge(alignedDelta,edge,left);
                            if(dot(remaining,remaining)>.000001f){
                                timeLeft*=left;
                                hit=TryMove(remaining);
                                if(ShouldAbortMovementTick(PHYS_Falling)||bJustTeleported()) return;
                            }
                        }
''')
    return s

def flying(s):
    s = replace(s, '    static const float cap70=float(std::clamp(VitaConfigInt("slide_speed",1200),500,2000));\n', '')
    return section(s, '    const bool launch70=', '\n\n\tfloat timeLeft', '''    const bool launch70 = chute70 && pos70.y > 900.f;
    const float speedLimit = launch70 ? std::max(maxSpeed, length(Velocity())) : maxSpeed;
    ApplyMovementAcceleration(elapsed, pawn->AccelRate(), zone->ZoneFluidFriction(), speedLimit);''')

edit(actors + 'Walking.cpp', walking)
edit(actors + 'Falling.cpp', falling)
edit(actors + 'Flying.cpp', flying)

edit('vita/NerfGameplay.h', lambda s: section(s, 'inline float glide(', 'inline float raiseOffset(', '''template<class V>
V remainingAlongEdge(const V& movement, const V& edge, float remainingFraction) {
    const float edgeSquared = edge.x * edge.x + edge.y * edge.y + edge.z * edge.z;
    if (edgeSquared <= .0001f || remainingFraction <= 0.f)
        return V(0.f);
    const float projection = movement.x * edge.x + movement.y * edge.y + movement.z * edge.z;
    return edge * (projection / edgeSquared * remainingFraction);
}
'''))

for name in ('CMakeLists.txt', 'vita_main.cpp', 'NerfSessionLog.h', 'VitaConfig.h', 'VitaRenderDevice.cpp'):
    edit('vita/' + name, lambda s: s.replace('00.73"', '00.74"').replace('B73', 'B74').replace('B74-B71CPU', 'B74-FreeRamp'))

(tools / 'ramp74.patch').write_text(''.join(diff), encoding='utf8')
