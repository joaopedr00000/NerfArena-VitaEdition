from pathlib import Path
from cortex_a9 import edit

def apply(v):
    edit(v/'VitaRenderDevice.h','TextureEntry* lastEntry = nullptr;', '''TextureEntry* lastEntry = nullptr;
    struct TextureSlot70 { uint64_t key=0, generation=0; TextureEntry* ptr=nullptr; };
    TextureSlot70 hot70[256]{};''')
    edit(v/'VitaRenderDevice.cpp','''		auto it = textures.find(key);
		if (it != textures.end())
			entry = &it->second;''','''        // Erase and clear both advance cacheGeneration. Rehash preserves references.
        auto& slot=hot70[((key>>6)^(key>>14)^key)&255];
        if(slot.generation==cacheGeneration && slot.key==key && slot.ptr)
            entry=slot.ptr;
        else {
            auto it=textures.find(key);
            if(it!=textures.end()){
                entry=&it->second;
                slot={key,uint64_t(cacheGeneration),entry};
            }
        }''')
    edit(v/'VitaRenderDevice.cpp','if(offscreen && !changed && NerfHud57::Outside','if(offscreen && !changed && (XL<=0 || YL<=0) && NerfHud57::Outside')

if __name__=='__main__':
    apply(Path('work/flipendo/vita'))
