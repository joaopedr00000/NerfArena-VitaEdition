// Prime constant BSP surface lighting after level startup. No GL commands,
// dynamic lights or animated effects. The first draw rechecks stamp and
// coordinates and uses the same dynamic-light path as a cold surface.
void LightSystem::WarmMaps52()
{
    const int ms=std::clamp(VitaConfigInt("light_warm_ms",1200),0,4000);
    if(!ms || !engine->LaunchInfo.IsNerfArenaBlast() || !VitaLightmapsOn() ||
       !engine->Level || !engine->LevelInfo || !engine->Level->Model) return;
    auto* model=engine->Level->Model;
    if(model->LightMap.empty() || model->Nodes.empty()) return;
    const auto start=NerfFrameMetrics::Now();
    const size_t limit=std::min<size_t>(8u*1024*1024,NerfCacheBudget::Allowance()/2);
    size_t bytes=0;
    if(limit<65536)return;
    for(const auto& node:model->Nodes) {
        if(node.NumVertices<3 || node.Surf<0 || size_t(node.Surf)>=model->Surfaces.size()) continue;
        const auto& s=model->Surfaces[node.Surf];
        const int i=s.LightMap;
        if(i<0 || size_t(i)>=model->LightMap.size() || (s.PolyFlags&PF_Unlit) ||
           size_t(s.pBase)>=model->Points.size() || size_t(s.vTextureU)>=model->Vectors.size() ||
           size_t(s.vTextureV)>=model->Vectors.size() || size_t(s.vNormal)>=model->Vectors.size())continue;
        const auto& lm=model->LightMap[i];
        if(lm.LightActors<0 || lm.UClamp<=0 || lm.VClamp<=0 || lm.UClamp>256 || lm.VClamp>256)continue;
        const size_t n=size_t(lm.UClamp)*lm.VClamp;
        const size_t cost=n*sizeof(vec3)+sizeof(WarmMap52)+64;
        if(cost+bytes>limit || NerfFrameMetrics::Now()-start>=uint64_t(ms)*1000)break;
        if(size_t(node.Zone1)>=model->Zones.size())continue;
        auto* zone=engine->GetZoneActor(node.Zone1);
        if(!zone)continue;
        uint32_t ambient=(uint32_t(zone->AmbientHue())<<16)|(uint32_t(zone->AmbientSaturation())<<8)|uint32_t(zone->AmbientBrightness());
        const uint64_t id=(uint64_t(lm.LMCacheID)<<32)|(uint64_t(ambient)<<8)|1;
        if(warmed52.find(id)!=warmed52.end())continue;
        int stamp=-100;
        size_t j=size_t(lm.LightActors);
        for(;j<model->Lights.size() && model->Lights[j];++j) {
            auto* l=model->Lights[j];
            const auto fx=l->LightEffect();
            if(l->LightType()!=LT_Steady || !l->bStatic() ||
               (fx!=LE_None && fx!=LE_Warp && fx!=LE_CloudCast && fx!=LE_NonIncidence))break;
            CheckLight(l);
            stamp=std::max(stamp,l->Light.LastUpdate);
        }
        if(j==size_t(lm.LightActors) || j>=model->Lights.size() || model->Lights[j] || stamp<0)continue;
        WarmMap52 warm;
        warm.coords.Origin=model->Points[s.pBase];
        warm.coords.XAxis=model->Vectors[s.vTextureU];
        warm.coords.YAxis=model->Vectors[s.vTextureV];
        warm.coords.ZAxis=model->Vectors[s.vNormal];
        warm.stamp=stamp;
        try {
            Builder.Setup(model,warm.coords,i);
            Builder.SetAmbientLight(zone);
            Builder.AddStaticLights(model,i);
            Builder.SaveStaticLight(warm.colors);
            warmed52.emplace(id,std::move(warm));
        } catch(const std::bad_alloc&) { break; }
        bytes+=cost;
    }
    NerfSessionLog::Write("LIGHT_WARM","maps="+std::to_string(warmed52.size())+
        " bytes_est="+std::to_string(bytes)+" us="+std::to_string(NerfFrameMetrics::Now()-start));
}
