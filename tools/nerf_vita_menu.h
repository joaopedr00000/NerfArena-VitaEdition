#pragma once
// B08 Native PDA layout adapter. Operates on the original, already-created
// UnrealScript widgets. Only use verified properties and original UI events.
namespace NerfVitaMenu {
inline UObject* Child(UObject* o,const char* n) {
    return o && o->HasProperty(n) ? o->GetUObject(n) : nullptr;
}
inline bool Visible(UObject* o) {
    return o && o->HasProperty("bWindowVisible") && o->GetBool("bWindowVisible");
}
inline void Hide(UObject* o,const char* n) {
    auto* w=Child(o,n);
    if(Visible(w)) CallEvent(w,"HideWindow");
}
inline void Float(UObject* w,const char* n,float v) {
    if(w && w->HasProperty(n) && w->GetFloat(n)!=v) w->SetFloat(n,v);
}
inline void Text(UObject* w,const char* n,const char* v) {
    if(w && w->HasProperty(n) && w->GetString(n)!=v) w->SetString(n,v);
}
inline void Caption(UObject* w,const char* v) {
    if(w && w->HasProperty("Text") && w->GetString("Text")!=v)
        CallEvent(w,"SetText",{ExpressionValue::StringValue(v)});
}
inline void Row(UObject* o,const char* n,float y) {
    Float(Child(o,n),"WinTop",y);
}
inline void Adapt(UObject* console) {
    auto* root=Child(console,"Root");
    if(!root || !root->HasProperty("MainWindow")) return;
    auto* pda=Child(Child(root,"MainWindow"),"ClientArea");
    if(!pda) return;
    // Keep the original PDA background, art, button textures and sound.
    // Replace only PC-oriented helper strings and compact the visible rows.
    static bool announced = false;
    if (!announced) {
        announced = true;
        if (auto* f = std::fopen(VITA_DATA_ROOT "/menu-B13.log", "w")) {
            std::fprintf(f, "Original Nerf PDA active; desktop settings adaptation applied\n");
            std::fclose(f);
        }
    }
    auto* help=Child(pda,"HelpWindow");
    Text(help,"DefaultHelp","X: Select   O / START: Close");
    Text(help,"DefaultMultiPlayerHelp","X: Select   O / START: Close");
    auto* opt=Child(pda,"OptionsScreen");
    auto* general=Child(opt,"GeneralScreen");
    if(Visible(opt) && Visible(general)) {
        for(const char* n: {"VideoLabel","VideoButton","DriverDesc",
            "FSLabel","FSOnButton","FSOffButton","ResolutionSelector",
            "TextureDetailSelector","SkinDetailSelector","SoundQualityLabel",
            "SoundQualityHighButton","SoundQualityLowButton","AdvancedLabel","AdvancedButton","MouseSlider"})
            Hide(general,n);
        Row(general,"BrightnessSlider",12);
        Row(general,"MusicVolumeSlider",48);
        Row(general,"SoundVolumeSlider",84);
        Caption(Child(general,"BrightnessSlider"),"Brightness");
        Caption(Child(general,"MusicVolumeSlider"),"Music volume");
        Caption(Child(general,"SoundVolumeSlider"),"Sound volume");
    }
    auto* controls=Child(pda,"ControlsScreen");
    if(Visible(controls)) {
        // Native input is fixed in this build; keyboard remapping and legacy
        // Windows joystick toggles do not affect sceCtrl. Keep useful settings.
        auto* other=Child(controls,"OtherControlsScreen");
        if(!Visible(other)) {
            Text(controls,"OtherButtonText","Vita");
            CallEvent(controls,"ShowOtherScreen");
            other=Child(controls,"OtherControlsScreen");
        }
        Hide(controls,"GeneralButton");
        Hide(controls,"MovementButton");
        Caption(Child(controls,"OtherButton"),"Vita controls");
        Float(Child(controls,"OtherButton"),"WinLeft",24);
        if(other) {
            for(const char* n: {"JoystickLabel","EnableJoystickButton","DisableJoystickButton",
                "MouseLookLabel","MouseLookOnButton","MouseLookOffButton"})
                Hide(other,n);
            Row(other,"MouseSensitivitySlider",12);
            Caption(Child(other,"MouseSensitivitySlider"),"Aim sensitivity");
            Row(other,"InvertMouseLabel",52);
            Caption(Child(other,"InvertMouseLabel"),"Invert aim Y");
            Row(other,"InvertMouseOnButton",47);
            Row(other,"InvertMouseOffButton",47);
            Row(other,"WeaponSwitchLabel",92);
            Row(other,"WeaponSwitchOnButton",87);
            Row(other,"WeaponSwitchOffButton",87);
        }
    }
}
}
