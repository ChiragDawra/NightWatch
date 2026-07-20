# Collections Standards (Blender scene organization)

```
NightWatch.blend
├─ COL_RoofTop            (Phase 1 hero environment)
│  ├─ SM_Building_Hero_A
│  ├─ SM_Building_Hero_B
│  └─ SM_RooftopProps
├─ COL_MainStreet          (Phase 1 landing zone)
│  ├─ SM_Building_Mid_*
│  └─ SM_Skyline_Instanced
├─ COL_Character
│  ├─ CH_NightWatchAvatar
│  └─ ANIM_* (actions, not objects — kept in the action editor)
├─ COL_Kit                 (source modular pieces, not placed in scene)
│  ├─ SM_Kit_WindowStrip
│  ├─ SM_Kit_Cornice
│  ├─ SM_Kit_RooftopUnit
│  └─ SM_Kit_BaseFloor
└─ COL_Reference            (moodboard planes, not exported)
```

Rule: nothing gets exported unless it's inside a `COL_` collection that a
task explicitly names as export scope. `COL_Reference` and `COL_Kit`
source pieces are never exported directly — only their instanced/assembled
results in `COL_RoofTop` / `COL_MainStreet`.
