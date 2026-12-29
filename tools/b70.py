"""B70: Nerf Arena Blast user-requested gameplay and content ports.

Adds on top of B69:
- Crosshair alternation by equipped weapon inventory group.
- NerfPractice console command: give all 10 Nerf weapons in local DeathMatchGame.
- Animated teleporter portal rings (green/blue counter-rotating).
- startup_arena render.cfg option to launch directly into a classic map.
- Numeric keys 1-10 bound to SwitchWeapon 1..10 for direct weapon selection.
"""
from pathlib import Path
import sys
import shutil
from cortex_a9 import once, edit


def main(root):
    v = root / "vita"
    e = root / "src/engine/SurrealEngine"
    actors = e / "Packages/Engine/Actors"
    render = e / "Render"
    for name in ("NerfGameplay.h","NerfPortals.h"):
        shutil.copyfile(Path(__file__).with_name(name),v/name)

    # --- render.cfg additions -------------------------------------------------
    p = v / "render.cfg"
    s = p.read_text()
    additions = [
        "weapon_reticles=1",
        "reticle_1=0",
        "reticle_2=1",
        "reticle_3=4",
        "reticle_4=5",
        "reticle_5=2",
        "reticle_6=3",
        "reticle_7=4",
        "reticle_8=0",
        "reticle_9=1",
        "reticle_10=5",
        "weapon_raise_ms=120",
        "touch_weapons=1",
        "practice_loaded=0",
        "portal_fx=1",
        "startup_arena=0",
        "slide_speed=1200",
        "slide_assist=1",
        "slide_trace=0",
        "bot_speed_pct=110",
        "bot_steering=1",
        "dodge_ms=300",
        "texture16=1",
    ]
    for line in additions:
        key = line.split("=")[0]
        if not any(l.startswith(key + "=") for l in s.splitlines()):
            s += "\n" + line
    p.write_text(s.rstrip()+"\n")

    # --- Build version --------------------------------------------------------
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B69" not in s:
            raise RuntimeError(name + ": expected B69 marker")
        p.write_text(s.replace("B69-ActorLifetime", "B70-UserRequests").replace("B69", "B70"))
    # Keep the last hardware reference logs for comparison.
    edit(v / "vita_main.cpp", "NerfOldLog(item.d_name,69)", "NerfOldLog(item.d_name,69 /* keep B69 */)")
    edit(v / "CMakeLists.txt", '"00.69"', '"00.70"')

    # --- Numeric weapon keys 1-10 in LoadKeybindings --------------------------
    p = e / "Engine.cpp"
    s = once(p.read_text(), 'keybindings["Joy4"] = "NextWeapon";',
             'keybindings["Joy4"] = "NextWeapon";\n'
             '    keybindings["Up"] = "ThrowWeapon";\n'
             '    for (int i = 1; i <= 10; ++i)\n'
             '        keybindings[std::to_string(i % 10)] = "SwitchWeapon " + std::to_string(i);\n'
             '    if (VitaConfigInt("practice_loaded", 0))\n'
             '        keybindings["Down"] = "NerfPractice";')
    p.write_text(s)

    # --- NerfPractice console command in ExecCommand --------------------------
    s = once(p.read_text(), 'bool Engine::ExecCommand(const Array<std::string>& args)\n{',
             'bool Engine::ExecCommand(const Array<std::string>& args)\n{\n'
             '    if (!args.empty() && args[0] == "NerfPractice") {\n'
             '        auto* player = viewport ? viewport->Actor() : nullptr;\n'
             '        if (!VitaConfigInt("practice_loaded", 0) || !player || !LevelInfo || LevelInfo->NetMode() != 0\n'
             '            || !GameInfo || !GameInfo->IsA("DeathMatchGame") || player->Health() <= 0\n'
             '            || player->bShowMenu() || VitaMenuMouse || player->bDeleteMe())\n'
             '            return true;\n'
             '        int added = 0;\n'
             '        for (const char* name : {\n'
             '            "SShot", "Ballzoka", "Turbofir", "Scatter", "MightyMo", "Pulsator",\n'
             '            "TripleShot", "Hyperst", "Sidewind", "Whomper"}) {\n'
             '            bool present = false;\n'
             '            for (auto* item = player->Inventory(); item; item = item->Inventory())\n'
             '                if (item->IsA(name)) { present = true; break; }\n'
             '            if (present) continue;\n'
             '            UClass* cls = nullptr;\n'
             '            try {\n'
             '                auto* pkg = packages->GetPackage(std::string(name) == "SShot" ? "NerfI" : "NerfWeapon");\n'
             '                if (pkg) cls = UObject::TryCast<UClass>(pkg->GetUObject("Class", name));\n'
             '            } catch (const std::exception& ex) {\n'
             '                NerfSessionLog::Write("ARSENAL", ex.what());\n'
             '            }\n'
             '            if (!cls || !UObject::TryCast<UWeapon>(cls->GetDefaultObject<UActor>())) continue;\n'
             '            auto* gun = player->Spawn(cls, player, std::nullopt, std::nullopt, std::nullopt);\n'
             '            if (!gun || gun->bDeleteMe()) continue;\n'
             '            CallEvent(gun, "GiveTo", { ExpressionValue::ObjectValue(player) });\n'
             '            if (gun->bDeleteMe() || gun->Owner() != player) continue;\n'
             '            CallEvent(gun, "GiveAmmo", { ExpressionValue::ObjectValue(player) });\n'
             '            CallEvent(gun, "SetSwitchPriority", { ExpressionValue::ObjectValue(player) });\n'
             '            ++added;\n'
             '        }\n'
             '        NerfSessionLog::Write("ARSENAL", "practice added=" + std::to_string(added), true);\n'
             '        return true;\n'
             '    }')
    p.write_text(s)

    # Ensure UWeapon and UPlayerPawn headers are available in Engine.cpp
    s = p.read_text()
    if '#include "Packages/Engine/Actors/Inventory/UWeapon.h"' not in s:
        s = once(s, '#include "Packages/Engine/Actors/Pawn/UPlayerPawn.h"',
                 '#include "Packages/Engine/Actors/Pawn/UPlayerPawn.h"\n'
                 '#include "Packages/Engine/Actors/Inventory/UWeapon.h"')
    p.write_text(s)

    # --- Crosshair alternation by weapon in RenderCanvas::PostRender ---------
    p = render / "RenderCanvas.cpp"
    s = once(p.read_text(), '#include "Precomp.h"',
             '#include "Precomp.h"\n'
             '#include "Packages/Engine/Actors/UHUD.h"\n'
             '#include "Packages/Engine/Actors/Info/ULevelInfo.h"\n'
             '#include "NerfGameplay.h"\n'
             '#include "VitaConfig.h"\n'
             '#include <array>')
    anchor = '''void RenderSubsystem::PostRender()
{
	Device->SetSceneNode(&Canvas.Frame);
	if (engine->viewport->Actor())
		do { NerfFrameMetrics::Scope cost(NerfFrameMetrics::hudPlayer57); auto arg50=ExpressionValue::ObjectValue(engine->canvas); VitaCallEvent(engine->viewport->Actor(), EventName::PostRender, &arg50, 1); } while (false);'''
    replacement = '''void RenderSubsystem::PostRender()
{
	Device->SetSceneNode(&Canvas.Frame);
	if (engine->viewport->Actor()) {
		static const bool reticlesOn = VitaConfigInt("weapon_reticles", 1) != 0;
		static const std::array<int, 11> choices = [] {
			std::array<int, 11> v{};
			v[1] = VitaConfigInt("reticle_1", 0);
			v[2] = VitaConfigInt("reticle_2", 1);
			v[3] = VitaConfigInt("reticle_3", 4);
			v[4] = VitaConfigInt("reticle_4", 5);
			v[5] = VitaConfigInt("reticle_5", 2);
			v[6] = VitaConfigInt("reticle_6", 3);
			v[7] = VitaConfigInt("reticle_7", 4);
			v[8] = VitaConfigInt("reticle_8", 0);
			v[9] = VitaConfigInt("reticle_9", 1);
			v[10] = VitaConfigInt("reticle_10", 5);
			return v;
		}();
		auto* player = engine->viewport->Actor();
		auto* hud = player->myHUD();
		auto* weapon = player->Weapon();
		const bool active = reticlesOn && hud && weapon && !player->bShowMenu() && !player->bBehindView()
			&& !player->bZooming() && !player->bShowScores()
			&& !engine->viewport->bShowWindowsMouse() && player->Health() > 0;
		const int slot = active ? weapon->InventoryGroup() : 0;
		const int saved = active ? hud->Crosshair() : 0;
		if (active && slot >= 1 && slot <= 10) {
			const bool owns = weapon->bOwnsCrosshair();
			const int preferred = choices[slot];
			hud->Crosshair() = NerfGameplay::reticle(slot,saved,owns,preferred);
		}
		do { NerfFrameMetrics::Scope cost(NerfFrameMetrics::hudPlayer57); auto arg50=ExpressionValue::ObjectValue(engine->canvas); VitaCallEvent(engine->viewport->Actor(), EventName::PostRender, &arg50, 1); } while (false);
		if (active && player->myHUD() == hud) hud->Crosshair() = saved;
	}'''
    s = once(s, anchor, replacement)
    start=s.index("void RenderSubsystem::DrawActor(")
    end=s.index("void RenderSubsystem::DrawClippedActor(",start)
    body=once(s[start:end],"actor->bHidden() = false;",'''const bool hidden70=actor->bHidden();
    const auto original70=actor->Location();
    static const int ms=std::clamp(VitaConfigInt("weapon_raise_ms",120),0,300);
    auto* player=engine->viewport->Actor();
    if(ms && player && player->Weapon()==actor && !player->bShowMenu() &&
       !player->bBehindView() && !player->bZooming() && engine->LevelInfo){
        static int last=-1;
        static float begin=0.f;
        const int slot=player->Weapon()->InventoryGroup();
        const float now=engine->LevelInfo->TimeSeconds();
        if(slot!=last || now<begin){begin=now;last=slot;}
        if(now-begin<ms*.001f)
            actor->Location()-=Coords::Rotation(engine->CameraRotation).ZAxis*
                (4.f*NerfGameplay::raiseOffset(now-begin,ms));
    }
    actor->bHidden() = false;''')
    body=once(body,"actor->bHidden() = true;","actor->bHidden()=hidden70; actor->Location()=original70;")
    s=s[:start]+body+s[end:]
    p.write_text(s)

    edit(render/"VisibleFrame.cpp",'#include "KW.h"','#include "KW.h"\n#include "NerfPortals.h"')
    edit(render/"VisibleFrame.cpp","translucent.Draw(this);",'''translucent.Draw(this);
    if (!PortalDepth && !MirrorFlag) NerfPortals::Draw(Device,&Frame,EyeLocation(),ViewRotation);''')
    p=v/"VitaRenderDevice.cpp"
    src=p.read_text()
    pos=src.index("void VitaRenderDevice::DrawGouraudTriangles(")
    line="TextureEntry* tex = GetTextureEntry(Info, !!(PolyFlags & PF_Masked), settings.textureLod, true);"
    pos=src.index(line,pos)
    p.write_text(src[:pos]+src[pos:].replace(line,line.replace("= GetTextureEntry",
        "= Info.CacheID==UINT64_MAX && !Info.Mips ? WhiteTexture() : GetTextureEntry"),1))
    edit(v/"vita_main.cpp",'#include "NerfSessionLog.h"','#include "NerfSessionLog.h"\n#include "NerfGameplay.h"')
    edit(v/"vita_main.cpp",'args.push_back("--fps=60");','''args.push_back("--fps=60");
            const std::string arena=NerfGameplay::arena(VitaConfigInt("startup_arena",0));
            if (!arena.empty() && extraArgs.empty()) {
                const std::string map=arena+".nrf";
                if(FolderExists(gameFolder+"/Maps/"+map)) args.push_back("--url="+map);
                else Log(("Missing arena: "+map).c_str());
            }''')
    edit(e/"Engine.cpp","CallEvent(pawn, EventName::TravelPostAccept);",'''const int dodge=VitaConfigInt("dodge_ms",300);
    if(dodge>=0) pawn->DodgeClickTime()=std::min(dodge,300)*.001f;
    CallEvent(pawn, EventName::TravelPostAccept);''')
    from movement70 import apply
    apply(actors)
    from cpu70 import apply as cpu
    cpu(v)

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
