import os

file_path = os.path.abspath(__file__)
CurrentDir = os.path.dirname(os.path.dirname(file_path))

PluginDir = CurrentDir + r"\Plugins"
ImportExportSettingsDir = CurrentDir + r"\ImportExportSettings"
ModKitAssetsDir = CurrentDir + r"\ModKitAssets"
UIDir = CurrentDir + r"\UI"
UIImgDir = UIDir + r"\img"
UISourceDir = UIDir + r"\Source"

FBXImportPreset = ImportExportSettingsDir + r"\inZOI_Import_FBX.fbximportpreset"
FBXExportPreset = ImportExportSettingsDir + r"\inZOI_Export_FBX.fbxexportpreset"

BodyDataDir = CurrentDir + r"\BodyData"
FaceDataDir = CurrentDir + r"\FaceData"
NeckLineDataDir = CurrentDir + r"\NeckLineData"
BaseBonesDir = CurrentDir + r"\BaseBones"
ClothDataDir = CurrentDir + r"\ClothData"
ClothDataDir_Male = ClothDataDir + r"\Male"
ClothDataDir_Female = ClothDataDir + r"\Female"
ClothDataDir_Child = ClothDataDir + r"\Child"

MaleBody = BodyDataDir + r"\MaleBody.fbx"
FemaleBody = BodyDataDir + r"\FemaleBody.fbx"
ChildBody = BodyDataDir + r"\ChildBody.fbx"
BabyBody = BodyDataDir + r"\BabyBody.fbx"

# Face material assignment / neckline weight JSONs (added for Face tab)
FaceMaterialAssignLOD457 = FaceDataDir + r"\face_material_assign_lod457.json"
MaleNeckLineWeights      = NeckLineDataDir + r"\male_neckLine_skinWeights.json"
FemaleNeckLineWeights    = NeckLineDataDir + r"\female_neckLine_skinWeights.json"

MaleBodyBones = BaseBonesDir + r"\MBodyBones.fbx"
FemaleBodyBones = BaseBonesDir + r"\FBodyBones.fbx"
ChildBodyBones = BaseBonesDir + r"\CBodyBones.fbx"
BabyBodyBones = BaseBonesDir + r"\BBodyBones.fbx"

MaleJointData = BodyDataDir + r"\MJointData.json"
FemaleJointData = BodyDataDir + r"\FJointData.json"
ChildJointData = BodyDataDir + r"\CJointData.json"
BabyJointData = BodyDataDir + r"\BJointData.json"

MaleDistanceData = BodyDataDir + r"\MDistanceData.json"
FemaleDistanceData = BodyDataDir + r"\FDistanceData.json"
ChildDistanceData = BodyDataDir + r"\CDistanceData.json"
BabyDistanceData = BodyDataDir + r"\BDistanceData.json"

UIDir_intoZOI_CSS = UIDir + r"\intoZOI_CSS.css"
UIDir_intoZOI_OverlayImage = UIImgDir + r"\inZOI_OverlayImage.png"

UIDir_intoZOI_KOR = UIDir + r"\intoZOI_KOR.ui"
UIDir_intoZOI_ENG = UIDir + r"\intoZOI_ENG.ui"
UIDir_intoZOI_SampleOutfit = UIDir + r"\intoZOI_SampleOutfit.ui"

FontVarDir = UIDir + r"\Font\Pretendard-1.3.9\public\variable"
FontStaDir = UIDir + r"\Font\Pretendard-1.3.9\public\static"

MaleIcon = UISourceDir + r"\MaleIcon.svg"
FemaleIcon = UISourceDir + r"\FemaleIcon.svg"
ChildIcon = UISourceDir + r"\ChildIcon.png"
ImportIcon = UISourceDir + r"\ImportIcon.svg"
CopyIcon = UISourceDir + r"\CopyIcon.svg"
SelCopyIcon = UISourceDir + r"\SelCopyIcon.svg"
ExportIcon = UISourceDir + r"\ExportIcon.svg"

TestAnimIcon = UISourceDir + r"\AnimBaseIcon.png"

AnimIcon_Default_Pose = UISourceDir + r"\AnimIcon_DefaultPose.png"
AnimIcon_Standing_1 = UISourceDir + r"\AnimIcon_Standing1.png"
AnimIcon_Standing_2 = UISourceDir + r"\AnimIcon_Standing2.png"
AnimIcon_Walking = UISourceDir + r"\AnimIcon_Walking.png"
AnimIcon_Running = UISourceDir + r"\AnimIcon_Running.png"
AnimIcon_Pose_For_Photo = UISourceDir + r"\AnimIcon_PoseForPhoto.png"
AnimIcon_Dancing_1 = UISourceDir + r"\AnimIcon_Dancing1.png"
AnimIcon_Dancing_3 = UISourceDir + r"\AnimIcon_Dancing3.png"
AnimIcon_Sitting = UISourceDir + r"\AnimIcon_Sitting.png"
AnimIcon_Confidently = UISourceDir + r"\AnimIcon_Confidently.png"
AnimIcon_Hand_On_Hip = UISourceDir + r"\AnimIcon_HandOnHip.png"

TestAnimDir = CurrentDir + r"\TestAnim"

TestAnimDir_M = TestAnimDir + r"\M"
TestAnimDir_F = TestAnimDir + r"\F"
TestAnimDir_C = TestAnimDir + r"\C"
TestAnimDir_B = TestAnimDir + r"\B"

Fat0 = r"\0"
Fat50 = r"\50"
Fat100 = r"\100"

TestAnim_M = r"\Anim_M_"
TestAnim_F = r"\Anim_F_"
TestAnim_C = r"\Anim_C_"
TestAnim_B = r"\Anim_B_"

Init = "Init.fbx"
Standing_1 = "Custom_Idle_A.fbx"
Standing_2 = "Cu_pose_11.fbx"
Walking = "Walk_F.fbx"
Running = "Jog_F.fbx"
Pose_For_Photo = "Target_Lover_TakePic.fbx"
Dancing_1 = "Target_Friend_Dance_Together.fbx"
Dancing_3 = "Emote_Dance158.fbx"
Sitting = "Sit_Chair_IdleA.fbx"
Confidently = "Confident.fbx"
Hand_On_Hip = "CLO_pose_4.fbx"