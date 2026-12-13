"""Reduce OpenAL calls and lock traffic in the generated Vita audio device."""
from pathlib import Path
from shutil import copyfile
import sys


def apply(root):
    engine = root / "src/engine/SurrealEngine"
    audio = engine / "Audio"
    al = audio / "OpenAL"
    copyfile(Path(__file__).with_name("nerf_audio_cache.h"), root / "vita/nerf_audio_cache.h")

    def edit(path, old, new):
        text = path.read_text()
        if text.count(old) != 1:
            raise RuntimeError(f"{path}: expected one audio anchor {old!r}")
        path.write_text(text.replace(old, new, 1))

    # The pinned engine uses only the OpenAL implementation. Query the state
    # after DoLoop just as before, without releasing and reacquiring alMutex.
    device = al / "OpenALAudioDevice.cpp"
    header = al / "OpenALAudioDevice.h"
    for path in (audio / "AudioDevice.h", header):
        edit(path, "void UpdateSound(int channel,", "bool UpdateSound(int channel,")
    edit(device, "void OpenALAudioDevice::UpdateSound(", "bool OpenALAudioDevice::UpdateSound(")
    edit(device, "source.DoLoop();", "source.DoLoop();\n\treturn source.IsPlaying();")
    call = "m_Device->UpdateSound((int)i, Playing.Location, volume * globalVolume, Playing.Radius, Playing.Pitch)"
    edit(engine / "Packages/Engine/Subsystems/USurrealAudioDevice.cpp",
         call + ";\n\t\t\t\tif (!m_Device->IsPlaying((int)i))", f"if (!{call})")

    # Source position, like pitch and radius, persists between buffer changes.
    source = al / "ALSoundSource.h"
    edit(source, '#include "Math/vec.h"', '#include "Math/vec.h"\n#include "nerf_audio_cache.h"')
    edit(source, "vec3 position = vec3(0.0f);", "NerfAudio::Position position;")
    edit(source, "void SetPosition(vec3& newPosition);",
         "void SetPosition(vec3& newPosition);\n\tvoid InvalidatePosition() { position.valid = false; }")
    edit(al / "ALSoundSource.cpp",
         "\tposition.x = newPosition.x;\n\tposition.y = newPosition.y;\n\tposition.z = -newPosition.z;\n"
         "\talSourcefv(id, AL_POSITION, &position[0]);",
         "\tif (position.Update(newPosition.x, newPosition.y, newPosition.z))\n"
         "\t\talSourcefv(id, AL_POSITION, position.xyz);")
    edit(header, "float currentMusicVolume = 0.0f;", "NerfAudio::Gain currentMusicVolume;")
    edit(device, "\talSourcef(alMusicSource, AL_GAIN, volume);",
         "\tif (currentMusicVolume.Update(volume))\n\t\talSourcef(alMusicSource, AL_GAIN, volume);")
    # Reissue the next update even if the device change was unsuccessful.
    reopen = "\tif (alcReopenDevice(alDevice, nullptr, reopenAttribs))"
    edit(device, reopen, "\tcurrentMusicVolume.valid = false;\n"
         "\tfor (auto& source : sources) source.InvalidatePosition();\n" + reopen)

    # A missing increment used to spin forever under alMutex on a non-first removal.
    edit(device, "\tauto it = sounds.begin();\n\twhile (it != sounds.end())",
         "\tfor (auto it = sounds.begin(); it != sounds.end(); ++it)")
    print("OpenAL: combine channel updates and state checks, reuse unchanged gain and position.")


if __name__ == "__main__":
    apply(Path(sys.argv[1]).resolve())
