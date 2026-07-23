"""Build ShigureShader materials and apply them to a project-local VRM.

Run with UnrealEditor-Cmd -ExecutePythonScript=<this file>.  The script only
creates plugin content under /ShigureShader and per-character generated content
under /Game/ShigureShaderGenerated/<mesh name>. Source VRM assets and engine files
are never edited.

Set SHIGURE_SOURCE_MESH_ASSET to the source Skeletal Mesh asset path. The source
model path is intentionally not stored in this distributable plugin.

Each source mesh gets a persistent Character Profile under
/Game/ShigureShaderProfiles. Set SHIGURE_CHARACTER_PROFILE to use another
profile asset. Exact material-slot rules in the profile take precedence over
the optional name-based fallback.
"""

import os
import re

import unreal


PLUGIN_ROOT = "/ShigureShader"
PLUGIN_MATERIAL_PATH = f"{PLUGIN_ROOT}/Materials"
PLUGIN_TEXTURE_PATH = f"{PLUGIN_ROOT}/Textures"
SOURCE_MESH_ASSET = os.environ.get("SHIGURE_SOURCE_MESH_ASSET", "").strip()
SOURCE_MESH_NAME = SOURCE_MESH_ASSET.rsplit("/", 1)[-1] if SOURCE_MESH_ASSET else "SK_VRM"
SOURCE_MESH_KEY = re.sub(r"[^A-Za-z0-9_]+", "_", SOURCE_MESH_NAME)
PROJECT_ROOT = "/Game/ShigureShaderGenerated"
MODEL_ROOT = f"{PROJECT_ROOT}/{SOURCE_MESH_KEY}"
PROFILE_ROOT = "/Game/ShigureShaderProfiles"
PROFILE_ASSET_OVERRIDE = os.environ.get("SHIGURE_CHARACTER_PROFILE", "").strip()
CHARACTER_PROFILE_ASSET = (
    PROFILE_ASSET_OVERRIDE
    or f"{PROFILE_ROOT}/P_{SOURCE_MESH_KEY}_ShigureProfile"
)
INSTANCE_PATH = f"{MODEL_ROOT}/Materials/Instances"
CHARACTER_PATH = f"{MODEL_ROOT}/Character"
TARGET_MESH_ASSET = f"{CHARACTER_PATH}/{SOURCE_MESH_NAME}_Shigure"
PREVIEW_MAP = "/Game/ThirdPerson/Maps/ThirdPersonMap"
UPDATE_PLACED_ACTORS = os.environ.get("SHIGURE_UPDATE_PLACED_ACTORS", "0").strip() == "1"
REBUILD_PLUGIN_ASSETS = os.environ.get("SHIGURE_REBUILD_PLUGIN_ASSETS", "0").strip() == "1"

WARM_RAMP_ASSET = f"{PLUGIN_TEXTURE_PATH}/NPR_Ramp_Warm"
COOL_RAMP_ASSET = f"{PLUGIN_TEXTURE_PATH}/NPR_Ramp_Cool"
WHITE_TEXTURE = "/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"
BLACK_TEXTURE = "/Engine/EngineResources/Black.Black"
NORMAL_TEXTURE = "/Engine/EngineMaterials/DefaultNormal.DefaultNormal"
SHADER_INCLUDE = "/Plugin/ShigureShader/Private/ShigureShaderCharacter.ush"


def log(message):
    unreal.log(f"[ShigureShader] {message}")


def clear_generated_directory(directory):
    """Delete generated assets without relying on UE 5.5 removing the folder itself."""
    if not unreal.EditorAssetLibrary.does_directory_exist(directory):
        unreal.EditorAssetLibrary.make_directory(directory)
        return
    for asset_path in unreal.EditorAssetLibrary.list_assets(directory, True, False):
        if not unreal.EditorAssetLibrary.delete_asset(asset_path):
            raise RuntimeError(f"Could not delete generated asset {asset_path}")
    unreal.EditorAssetLibrary.make_directory(directory)


def set_prop(obj, name, value):
    obj.set_editor_property(name, value)
    return obj


def create_expression(material, expression_class, x, y):
    return unreal.MaterialEditingLibrary.create_material_expression(material, expression_class, x, y)


def connect(source, output_name, target, input_name):
    if not unreal.MaterialEditingLibrary.connect_material_expressions(source, output_name, target, input_name):
        raise RuntimeError(
            f"Failed to connect {source.get_name()}:{output_name} -> {target.get_name()}:{input_name}"
        )


def connect_property(source, output_name, material_property):
    if not unreal.MaterialEditingLibrary.connect_material_property(source, output_name, material_property):
        raise RuntimeError(f"Failed to connect {source.get_name()} to {material_property}")


def mask(material, source, channels, x, y):
    result = create_expression(material, unreal.MaterialExpressionComponentMask, x, y)
    set_prop(result, "r", "R" in channels)
    set_prop(result, "g", "G" in channels)
    set_prop(result, "b", "B" in channels)
    set_prop(result, "a", "A" in channels)
    connect(source, "", result, "")
    return result


def multiply(material, a, a_output, b, b_output, x, y):
    result = create_expression(material, unreal.MaterialExpressionMultiply, x, y)
    connect(a, a_output, result, "A")
    connect(b, b_output, result, "B")
    return result


def constant(material, value, x, y):
    result = create_expression(material, unreal.MaterialExpressionConstant, x, y)
    set_prop(result, "r", value)
    return result


def one_minus(material, source, x, y):
    result = create_expression(material, unreal.MaterialExpressionOneMinus, x, y)
    connect(source, "", result, "")
    return result


def texture_parameter(material, name, texture_path, sampler_type, x, y, priority=0):
    result = create_expression(material, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
    set_prop(result, "parameter_name", name)
    set_prop(result, "group", "01 VRM Textures")
    set_prop(result, "sort_priority", priority)
    set_prop(result, "texture", unreal.load_asset(texture_path))
    set_prop(result, "sampler_type", sampler_type)
    return result


def texture_object_parameter(material, name, texture_path, x, y, priority=0):
    result = create_expression(material, unreal.MaterialExpressionTextureObjectParameter, x, y)
    set_prop(result, "parameter_name", name)
    set_prop(result, "group", "02 NPR Ramps")
    set_prop(result, "sort_priority", priority)
    set_prop(result, "texture", unreal.load_asset(texture_path))
    return result


def vector_parameter(material, name, value, x, y, group, priority=0):
    result = create_expression(material, unreal.MaterialExpressionVectorParameter, x, y)
    set_prop(result, "parameter_name", name)
    set_prop(result, "default_value", unreal.LinearColor(*value))
    set_prop(result, "group", group)
    set_prop(result, "sort_priority", priority)
    return result


def rgb_parameter(material, name, value, x, y, group, priority=0):
    source = vector_parameter(material, name, value, x, y, group, priority)
    return mask(material, source, "RGB", x + 220, y)


def scalar_parameter(material, name, value, limits, x, y, group, priority=0):
    result = create_expression(material, unreal.MaterialExpressionScalarParameter, x, y)
    set_prop(result, "parameter_name", name)
    set_prop(result, "default_value", value)
    set_prop(result, "slider_min", limits[0])
    set_prop(result, "slider_max", limits[1])
    set_prop(result, "group", group)
    set_prop(result, "sort_priority", priority)
    return result


def make_custom(material, title, input_names, code, x=100, y=-250, output_type=None):
    custom = create_expression(material, unreal.MaterialExpressionCustom, x, y)
    inputs = []
    for input_name in input_names:
        custom_input = unreal.CustomInput()
        custom_input.set_editor_property("input_name", input_name)
        inputs.append(custom_input)
    set_prop(custom, "inputs", inputs)
    set_prop(
        custom,
        "output_type",
        output_type or unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    set_prop(custom, "description", title)
    set_prop(custom, "include_file_paths", [SHADER_INCLUDE])
    set_prop(custom, "code", code)
    return custom


def configure_character_material(material, receives_scene_lighting=True):
    set_prop(material, "material_domain", unreal.MaterialDomain.MD_SURFACE)
    set_prop(material, "blend_mode", unreal.BlendMode.BLEND_MASKED)
    set_prop(
        material,
        "shading_model",
        unreal.MaterialShadingModel.MSM_DEFAULT_LIT
        if receives_scene_lighting
        else unreal.MaterialShadingModel.MSM_UNLIT,
    )
    if receives_scene_lighting:
        set_prop(material, "tangent_space_normal", False)
    set_prop(material, "two_sided", True)
    set_prop(material, "opacity_mask_clip_value", 0.333)
    set_prop(material, "used_with_skeletal_mesh", True)


def make_common_inputs(material):
    base_texture = texture_parameter(
        material,
        "mtoon_tex_MainTex",
        WHITE_TEXTURE,
        unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
        -1800,
        -560,
        0,
    )
    normal_texture = texture_parameter(
        material,
        "mtoon_tex_BumpMap",
        NORMAL_TEXTURE,
        unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
        -1800,
        20,
        1,
    )
    emission_texture = texture_parameter(
        material,
        "mtoon_tex_EmissionMap",
        BLACK_TEXTURE,
        unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
        -1800,
        350,
        2,
    )
    base_tint = rgb_parameter(
        material, "mtoon_Color", (1.0, 1.0, 1.0, 1.0), -1800, -360, "01 VRM Textures", 3
    )
    emission_tint = rgb_parameter(
        material, "mtoon_EmissionColor", (0.0, 0.0, 0.0, 1.0), -1800, 540, "01 VRM Textures", 4
    )
    base_color = multiply(material, base_texture, "RGB", base_tint, "", -1300, -510)
    emission = multiply(material, emission_texture, "RGB", emission_tint, "", -1300, 390)
    normal_ws = create_expression(material, unreal.MaterialExpressionVertexNormalWS, -1120, -50)
    view_direction = create_expression(material, unreal.MaterialExpressionCameraVectorWS, -1120, 90)
    light_direction = rgb_parameter(
        material,
        "NPR_LightDirectionWS",
        (0.55, -0.45, 0.70, 0.0),
        -1120,
        -760,
        "03 Lighting",
        0,
    )

    connect_property(base_texture, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    # The physical lighting normal is aligned with the key light. This keeps
    # direct lighting flat while Unreal's shadow map still attenuates it.
    connect_property(light_direction, "", unreal.MaterialProperty.MP_NORMAL)
    return {
        "BaseColor": base_color,
        "NormalWS": normal_ws,
        "ViewDirectionWS": view_direction,
        "LightDirectionWS": light_direction,
        "Emission": emission,
    }


def add_ramp_inputs(material, defaults):
    return {
        "WarmRamp": texture_object_parameter(material, "NPR_WarmRamp", WARM_RAMP_ASSET, -1050, 350, 0),
        "CoolRamp": texture_object_parameter(material, "NPR_CoolRamp", COOL_RAMP_ASSET, -1050, 490, 1),
        "WarmCoolBlend": scalar_parameter(
            material, "NPR_WarmCoolBlend", defaults["warm_cool"], (0.0, 1.0), -700, 350, "02 NPR Ramps", 2
        ),
        "RampRow": scalar_parameter(
            material, "NPR_RampRow", defaults["ramp_row"], (0.0, 1.0), -700, 490, "02 NPR Ramps", 3
        ),
    }


def finish_material(material, custom, shadow_receive_strength, ambient_fill_strength=0.45):
    receive = scalar_parameter(
        material,
        "NPR_ShadowReceiveStrength",
        shadow_receive_strength,
        (0.0, 1.0),
        420,
        -120,
        "03 Lighting",
        10,
    )
    ambient_fill = scalar_parameter(
        material,
        "NPR_AmbientFillStrength",
        ambient_fill_strength,
        (0.0, 1.0),
        650,
        140,
        "03 Lighting",
        11,
    )
    fill = one_minus(material, receive, 650, 40)
    weighted_fill = multiply(material, fill, "", ambient_fill, "", 870, 60)
    lit_color = multiply(material, custom, "", receive, "", 880, -180)
    unlit_fill = multiply(material, custom, "", weighted_fill, "", 1100, 80)
    roughness = constant(material, 1.0, 880, 260)
    zero_specular = constant(material, 0.0, 880, 360)
    zero_metallic = constant(material, 0.0, 880, 460)

    connect_property(lit_color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    connect_property(unlit_fill, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    connect_property(roughness, "", unreal.MaterialProperty.MP_ROUGHNESS)
    connect_property(zero_specular, "", unreal.MaterialProperty.MP_SPECULAR)
    connect_property(zero_metallic, "", unreal.MaterialProperty.MP_METALLIC)
    unreal.MaterialEditingLibrary.layout_material_expressions(material)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material, False)
    log(f"Created master material {material.get_path_name()}")


def create_body_master(asset_tools, asset_name, defaults):
    material = asset_tools.create_asset(asset_name, PLUGIN_MATERIAL_PATH, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError(f"Could not create {asset_name}")
    configure_character_material(material)
    inputs = make_common_inputs(material)
    inputs.update(add_ramp_inputs(material, defaults))
    inputs["ControlMap"] = texture_parameter(
        material,
        "NPR_ControlMap",
        WHITE_TEXTURE,
        unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
        -1050,
        650,
        5,
    )

    specs = [
        ("ShadowEdge", "NPR_ShadowEdge", defaults["shadow_edge"], (0.0, 1.0)),
        ("ShadowSoftness", "NPR_ShadowSoftness", defaults["shadow_softness"], (0.001, 0.25)),
        ("ShadowStrength", "NPR_ShadowStrength", defaults["shadow_strength"], (0.0, 1.0)),
        ("ToonStrength", "NPR_ToonStrength", defaults["toon_strength"], (0.0, 1.0)),
        ("MatteShadowStrength", "NPR_MatteShadowStrength", defaults["matte_shadow"], (0.0, 1.0)),
        ("Roughness", "NPR_Roughness", defaults["roughness"], (0.02, 1.0)),
        ("SpecularStrength", "NPR_SpecularStrength", defaults["specular"], (0.0, 1.0)),
        ("Metallic", "NPR_Metallic", defaults["metallic"], (0.0, 1.0)),
        ("AOIntensity", "NPR_AOIntensity", defaults["ao"], (0.0, 1.0)),
        ("ColorDensity", "NPR_ColorDensity", defaults["color_density"], (0.0, 1.0)),
        ("RimStrength", "NPR_RimStrength", defaults["rim"], (0.0, 1.0)),
        ("Saturation", "NPR_Saturation", defaults["saturation"], (0.0, 2.0)),
    ]
    for index, (input_name, parameter_name, value, limits) in enumerate(specs):
        inputs[input_name] = scalar_parameter(
            material,
            parameter_name,
            value,
            limits,
            -430 + (index // 5) * 270,
            -720 + (index % 5) * 140,
            "04 Surface",
            index,
        )
    inputs["RimColor"] = rgb_parameter(
        material, "NPR_RimColor", defaults["rim_color"], -380, 120, "04 Surface", 20
    )

    input_names = [
        "BaseColor", "NormalWS", "ViewDirectionWS", "LightDirectionWS", "ControlMap",
        "WarmRamp", "CoolRamp", "WarmCoolBlend", "RampRow", "ShadowEdge",
        "ShadowSoftness", "ShadowStrength", "ToonStrength", "MatteShadowStrength", "Roughness", "SpecularStrength", "Metallic",
        "AOIntensity", "ColorDensity", "RimColor", "RimStrength", "Saturation", "Emission",
    ]
    custom = make_custom(
        material,
        f"{asset_name} - ramped character lighting",
        input_names,
        "return ShigureShaderBody(BaseColor, NormalWS, ViewDirectionWS, LightDirectionWS, ControlMap, "
        "WarmRamp, WarmRampSampler, CoolRamp, CoolRampSampler, WarmCoolBlend, RampRow, "
        "ShadowEdge, ShadowSoftness, ShadowStrength, ToonStrength, MatteShadowStrength, Roughness, SpecularStrength, Metallic, "
        "AOIntensity, ColorDensity, RimColor, RimStrength, Saturation, Emission);",
    )
    for name in input_names:
        connect(inputs[name], "", custom, name)
    finish_material(material, custom, defaults["shadow_receive"])
    return material


def create_face_master(asset_tools):
    name = "M_NPR_Face"
    material = asset_tools.create_asset(name, PLUGIN_MATERIAL_PATH, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError(f"Could not create {name}")
    configure_character_material(material)
    inputs = make_common_inputs(material)
    inputs["FaceUV"] = create_expression(material, unreal.MaterialExpressionTextureCoordinate, -1080, 260)
    inputs["HeadForwardWS"] = rgb_parameter(
        material, "NPR_HeadForwardWS", (0.0, -1.0, 0.0, 0.0), -1050, 430, "03 Lighting", 1
    )
    inputs["HeadRightWS"] = rgb_parameter(
        material, "NPR_HeadRightWS", (1.0, 0.0, 0.0, 0.0), -1050, 570, "03 Lighting", 2
    )
    inputs["HeadUpWS"] = rgb_parameter(
        material, "NPR_HeadUpWS", (0.0, 0.0, 1.0, 0.0), -1050, 710, "03 Lighting", 3
    )
    inputs["FaceSDF"] = texture_object_parameter(material, "NPR_FaceSDF", WHITE_TEXTURE, -700, 560, 4)
    inputs["UseFaceSDF"] = scalar_parameter(
        material, "NPR_UseFaceSDF", 0.0, (0.0, 1.0), -430, 560, "05 Face", 0
    )
    inputs["EnvironmentVisibility"] = scalar_parameter(
        material, "NPR_EnvironmentVisibility", 1.0, (0.0, 1.0), -430, 710, "03 Lighting", 12
    )
    inputs["ColorDensity"] = scalar_parameter(
        material, "NPR_ColorDensity", 0.24, (0.0, 1.0), -100, 640, "04 Surface", 3
    )
    inputs["ShadowColor"] = rgb_parameter(
        material, "NPR_FaceShadowColor", (0.80, 0.82, 0.86, 1.0), -430, -700, "05 Face", 1
    )
    inputs["ShadowSoftness"] = scalar_parameter(
        material, "NPR_FaceShadowSoftness", 0.180, (0.001, 0.25), -430, -540, "05 Face", 2
    )
    inputs["SSSColor"] = rgb_parameter(
        material, "NPR_FaceSSSColor", (0.0, 0.0, 0.0, 1.0), -430, -370, "05 Face", 3
    )
    inputs["SSSWidth"] = scalar_parameter(
        material, "NPR_FaceSSSWidth", 0.060, (0.005, 0.30), -430, -200, "05 Face", 4
    )
    inputs["RimColor"] = rgb_parameter(
        material, "NPR_RimColor", (0.28, 0.38, 0.55, 1.0), -100, 180, "04 Surface", 0
    )
    inputs["RimStrength"] = scalar_parameter(
        material, "NPR_RimStrength", 0.0, (0.0, 1.0), -100, 330, "04 Surface", 1
    )
    inputs["Saturation"] = scalar_parameter(
        material, "NPR_Saturation", 1.03, (0.0, 2.0), -100, 480, "04 Surface", 2
    )

    input_names = [
        "BaseColor", "FaceUV", "NormalWS", "ViewDirectionWS", "LightDirectionWS",
        "HeadForwardWS", "HeadRightWS", "HeadUpWS", "EnvironmentVisibility", "FaceSDF", "UseFaceSDF", "ColorDensity",
        "ShadowColor", "ShadowSoftness", "SSSColor", "SSSWidth",
        "RimColor", "RimStrength", "Saturation", "Emission",
    ]
    custom = make_custom(
        material,
        "Face SDF / head-space lighting",
        input_names,
        "return ShigureShaderFace(BaseColor, FaceUV, NormalWS, ViewDirectionWS, LightDirectionWS, "
        "HeadForwardWS, HeadRightWS, HeadUpWS, EnvironmentVisibility, FaceSDF, FaceSDFSampler, UseFaceSDF, ColorDensity, "
        "ShadowColor, ShadowSoftness, SSSColor, SSSWidth, RimColor, "
        "RimStrength, Saturation, Emission);",
    )
    for input_name in input_names:
        connect(inputs[input_name], "", custom, input_name)
    # Most face brightness now comes from Default Lit so real scene shadow can
    # darken it. Front-hair sections stop casting below to keep the forehead clean.
    finish_material(material, custom, 0.50, 0.36)
    return material


def create_hair_master(asset_tools):
    name = "M_NPR_Hair"
    material = asset_tools.create_asset(name, PLUGIN_MATERIAL_PATH, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError(f"Could not create {name}")
    configure_character_material(material)
    defaults = {
        "warm_cool": 0.45,
        "ramp_row": 0.625,
    }
    inputs = make_common_inputs(material)
    inputs.update(add_ramp_inputs(material, defaults))
    inputs["TangentWS"] = create_expression(material, unreal.MaterialExpressionVertexTangentWS, -1070, 230)
    inputs["ControlMap"] = texture_parameter(
        material,
        "NPR_ControlMap",
        WHITE_TEXTURE,
        unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
        -1050,
        680,
        5,
    )
    scalar_specs = [
        ("ShadowEdge", "NPR_ShadowEdge", 0.50, (0.0, 1.0)),
        ("ShadowSoftness", "NPR_ShadowSoftness", 0.100, (0.001, 0.25)),
        ("ShadowStrength", "NPR_ShadowStrength", 0.34, (0.0, 1.0)),
        ("ToonStrength", "NPR_ToonStrength", 0.05, (0.0, 1.0)),
        ("MatteShadowStrength", "NPR_MatteShadowStrength", 0.36, (0.0, 1.0)),
        ("ColorDensity", "NPR_ColorDensity", 0.34, (0.0, 1.0)),
        ("PrimarySpecularStrength", "NPR_HairPrimarySpecular", 0.0, (0.0, 1.0)),
        ("SecondarySpecularStrength", "NPR_HairSecondarySpecular", 0.0, (0.0, 1.0)),
        ("SpecularShift", "NPR_HairSpecularShift", 0.18, (-1.0, 1.0)),
        ("RimStrength", "NPR_RimStrength", 0.0, (0.0, 1.0)),
        ("Saturation", "NPR_Saturation", 1.07, (0.0, 2.0)),
    ]
    for index, (input_name, parameter_name, value, limits) in enumerate(scalar_specs):
        inputs[input_name] = scalar_parameter(
            material, parameter_name, value, limits, -430 + (index // 4) * 270,
            -720 + (index % 4) * 150, "05 Hair", index
        )
    inputs["PrimarySpecularColor"] = rgb_parameter(
        material, "NPR_HairPrimaryColor", (0.68, 0.92, 1.0, 1.0), -380, 80, "05 Hair", 10
    )
    inputs["SecondarySpecularColor"] = rgb_parameter(
        material, "NPR_HairSecondaryColor", (0.30, 0.56, 0.88, 1.0), -380, 240, "05 Hair", 11
    )
    inputs["RimColor"] = rgb_parameter(
        material, "NPR_RimColor", (0.18, 0.40, 0.66, 1.0), -380, 400, "04 Surface", 0
    )
    input_names = [
        "BaseColor", "NormalWS", "TangentWS", "ViewDirectionWS", "LightDirectionWS", "ControlMap",
        "WarmRamp", "CoolRamp", "WarmCoolBlend", "RampRow", "ShadowEdge", "ShadowSoftness",
        "ShadowStrength", "ToonStrength", "MatteShadowStrength", "ColorDensity", "PrimarySpecularStrength", "SecondarySpecularStrength", "SpecularShift",
        "PrimarySpecularColor", "SecondarySpecularColor", "RimColor", "RimStrength", "Saturation", "Emission",
    ]
    custom = make_custom(
        material,
        "Dual-lobe tangent hair lighting",
        input_names,
        "return ShigureShaderHair(BaseColor, NormalWS, TangentWS, ViewDirectionWS, LightDirectionWS, "
        "ControlMap, WarmRamp, WarmRampSampler, CoolRamp, CoolRampSampler, WarmCoolBlend, RampRow, "
        "ShadowEdge, ShadowSoftness, ShadowStrength, ToonStrength, MatteShadowStrength, ColorDensity, PrimarySpecularStrength, SecondarySpecularStrength, "
        "SpecularShift, PrimarySpecularColor, SecondarySpecularColor, RimColor, RimStrength, Saturation, Emission);",
    )
    for input_name in input_names:
        connect(inputs[input_name], "", custom, input_name)
    finish_material(material, custom, 0.66)
    return material


def create_eye_master(asset_tools):
    name = "M_NPR_Eye"
    material = asset_tools.create_asset(name, PLUGIN_MATERIAL_PATH, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError(f"Could not create {name}")
    configure_character_material(material)
    inputs = make_common_inputs(material)
    inputs["ShadowStrength"] = scalar_parameter(
        material, "NPR_EyeShadowStrength", 0.08, (0.0, 1.0), -420, -500, "05 Eye", 0
    )
    inputs["ColorDensity"] = scalar_parameter(
        material, "NPR_ColorDensity", 0.12, (0.0, 1.0), -420, -180, "05 Eye", 2
    )
    inputs["Saturation"] = scalar_parameter(
        material, "NPR_Saturation", 1.05, (0.0, 2.0), -420, -340, "05 Eye", 1
    )
    input_names = [
        "BaseColor", "NormalWS", "ViewDirectionWS", "LightDirectionWS", "ColorDensity", "ShadowStrength", "Saturation", "Emission"
    ]
    custom = make_custom(
        material,
        "Eye and face-detail lighting",
        input_names,
        "return ShigureShaderEye(BaseColor, NormalWS, ViewDirectionWS, LightDirectionWS, ColorDensity, "
        "ShadowStrength, Saturation, Emission);",
    )
    for input_name in input_names:
        connect(inputs[input_name], "", custom, input_name)
    finish_material(material, custom, 0.48)
    return material


def create_face_feature_overlay_master(asset_tools):
    name = "M_NPR_FaceFeatureOverlay"
    material = asset_tools.create_asset(name, PLUGIN_MATERIAL_PATH, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError(f"Could not create {name}")

    set_prop(material, "material_domain", unreal.MaterialDomain.MD_SURFACE)
    set_prop(material, "blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    set_prop(material, "shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    set_prop(material, "two_sided", True)
    set_prop(material, "disable_depth_test", True)
    set_prop(material, "used_with_skeletal_mesh", True)

    base_texture = texture_parameter(
        material, "mtoon_tex_MainTex", WHITE_TEXTURE,
        unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -1350, -420, 0
    )
    emission_texture = texture_parameter(
        material, "mtoon_tex_EmissionMap", BLACK_TEXTURE,
        unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -1350, 120, 1
    )
    base_tint = rgb_parameter(
        material, "mtoon_Color", (1.0, 1.0, 1.0, 1.0), -1350, -180, "01 VRM Textures", 2
    )
    emission_tint = rgb_parameter(
        material, "mtoon_EmissionColor", (0.0, 0.0, 0.0, 1.0), -1350, 340, "01 VRM Textures", 3
    )
    base_color = multiply(material, base_texture, "RGB", base_tint, "", -940, -380)
    emission = multiply(material, emission_texture, "RGB", emission_tint, "", -940, 160)
    view_direction = create_expression(material, unreal.MaterialExpressionCameraVectorWS, -940, 360)
    pixel_depth = create_expression(material, unreal.MaterialExpressionPixelDepth, -940, 680)
    scene_depth = create_expression(material, unreal.MaterialExpressionSceneDepth, -940, 820)
    head_forward = rgb_parameter(
        material, "NPR_HeadForwardWS", (0.0, -1.0, 0.0, 0.0), -940, 520, "03 Lighting", 0
    )
    color_density = scalar_parameter(
        material, "NPR_ColorDensity", 0.12, (0.0, 1.0), -610, -160, "04 Surface", 0
    )
    overlay_opacity = scalar_parameter(
        material, "NPR_FaceFeatureOverlayOpacity", 0.68, (0.0, 1.0), -610, 480, "05 Face Overlay", 0
    )

    color_inputs = ["BaseColor", "ColorDensity", "Emission"]
    color_custom = make_custom(
        material,
        "Face feature color over front hair",
        color_inputs,
        "return ShigureShaderFaceFeatureOverlayColor(BaseColor, ColorDensity, Emission);",
        0,
        -260,
    )
    for input_name, source in (
        ("BaseColor", base_color),
        ("ColorDensity", color_density),
        ("Emission", emission),
    ):
        connect(source, "", color_custom, input_name)

    opacity_inputs = [
        "BaseAlpha", "ViewDirectionWS", "HeadForwardWS", "PixelDepth", "SceneDepth", "OverlayOpacity"
    ]
    opacity_custom = make_custom(
        material,
        "Front-facing eye and brow visibility",
        opacity_inputs,
        "return ShigureShaderFaceFeatureOverlayOpacity(BaseAlpha, ViewDirectionWS, HeadForwardWS, "
        "PixelDepth, SceneDepth, OverlayOpacity);",
        0,
        180,
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    connect(base_texture, "A", opacity_custom, "BaseAlpha")
    connect(view_direction, "", opacity_custom, "ViewDirectionWS")
    connect(head_forward, "", opacity_custom, "HeadForwardWS")
    connect(pixel_depth, "", opacity_custom, "PixelDepth")
    connect(scene_depth, "", opacity_custom, "SceneDepth")
    connect(overlay_opacity, "", opacity_custom, "OverlayOpacity")

    connect_property(color_custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    connect_property(opacity_custom, "", unreal.MaterialProperty.MP_OPACITY)
    unreal.MaterialEditingLibrary.layout_material_expressions(material)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material, False)
    log(f"Created master material {material.get_path_name()}")
    return material


def create_outline_master(asset_tools):
    name = "M_NPR_Outline"
    material = asset_tools.create_asset(name, PLUGIN_MATERIAL_PATH, unreal.Material, unreal.MaterialFactoryNew())
    if not material:
        raise RuntimeError(f"Could not create {name}")
    configure_character_material(material, False)

    color = rgb_parameter(
        material, "NPR_OutlineColor", (0.040, 0.052, 0.078, 1.0), -700, -280, "01 Outline", 0
    )
    width = scalar_parameter(
        material, "NPR_OutlineWidth", 0.16, (0.0, 5.0), -700, 20, "01 Outline", 1
    )
    enabled = scalar_parameter(
        material, "NPR_OutlineEnabled", 1.0, (0.0, 1.0), -700, 180, "01 Outline", 2
    )
    vertex_normal = create_expression(material, unreal.MaterialExpressionVertexNormalWS, -700, -100)
    world_offset = multiply(material, vertex_normal, "", width, "", -350, -40)
    two_sided_sign = create_expression(material, unreal.MaterialExpressionTwoSidedSign, -700, 380)
    negative_one = create_expression(material, unreal.MaterialExpressionConstant, -700, 520)
    set_prop(negative_one, "r", -1.0)
    backface = multiply(material, two_sided_sign, "", negative_one, "", -420, 410)
    backface_saturated = create_expression(material, unreal.MaterialExpressionSaturate, -180, 410)
    connect(backface, "", backface_saturated, "")
    opacity = multiply(material, backface_saturated, "", enabled, "", 50, 410)

    connect_property(color, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if not unreal.ShigureShaderMaterialLibrary.connect_world_position_offset(material, world_offset, ""):
        raise RuntimeError("Failed to connect the outline world-position offset")
    connect_property(opacity, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    unreal.MaterialEditingLibrary.layout_material_expressions(material)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material, False)
    log(f"Created master material {material.get_path_name()}")
    return material


def plugin_source_asset_path(filename):
    return os.path.join(unreal.Paths.project_plugins_dir(), "ShigureShader", "SourceAssets", filename)


def import_ramp(asset_tools, filename):
    task = unreal.AssetImportTask()
    set_prop(task, "filename", plugin_source_asset_path(filename))
    set_prop(task, "destination_path", PLUGIN_TEXTURE_PATH)
    set_prop(task, "automated", True)
    set_prop(task, "replace_existing", True)
    set_prop(task, "save", True)
    asset_tools.import_asset_tasks([task])
    if not task.get_editor_property("imported_object_paths"):
        raise RuntimeError(f"Could not import ramp: {filename}")
    texture = unreal.load_asset(task.get_editor_property("imported_object_paths")[0])
    set_prop(texture, "srgb", False)
    set_prop(texture, "filter", unreal.TextureFilter.TF_BILINEAR)
    set_prop(texture, "address_x", unreal.TextureAddress.TA_CLAMP)
    set_prop(texture, "address_y", unreal.TextureAddress.TA_CLAMP)
    set_prop(texture, "mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    if not unreal.ShigureShaderMaterialLibrary.clear_texture_import_metadata(texture):
        raise RuntimeError(f"Could not clear ramp import metadata: {filename}")
    unreal.EditorAssetLibrary.save_loaded_asset(texture, False)
    log(f"Imported ramp {texture.get_path_name()}")
    return texture


def parameter_names(material_instance, kind):
    library = unreal.MaterialEditingLibrary
    if kind == "texture":
        values = library.get_texture_parameter_names(material_instance)
    elif kind == "vector":
        values = library.get_vector_parameter_names(material_instance)
    else:
        values = []
    return {str(value) for value in values}


def first_texture(material_instance, available_names, candidates):
    for candidate in candidates:
        if candidate in available_names:
            value = unreal.MaterialEditingLibrary.get_material_instance_texture_parameter_value(
                material_instance, candidate
            )
            if value:
                return value
    return None


def first_vector(material_instance, available_names, candidates, fallback):
    for candidate in candidates:
        if candidate in available_names:
            return unreal.MaterialEditingLibrary.get_material_instance_vector_parameter_value(
                material_instance, candidate
            )
    return fallback


def classify_material(material_name, slot_name=""):
    lowered = f"{slot_name} {material_name}".lower()
    if "_face_00_skin" in lowered:
        return "face"
    if "hair" in lowered:
        return "hair"
    if any(token in lowered for token in ("eye", "brow", "mouth", "eyeline")):
        return "eye"
    if "skin" in lowered:
        return "skin"
    return "body"


def should_disable_shadow_casting(material_name, slot_name=""):
    lowered = f"{slot_name} {material_name}".lower()
    is_front_hair = "hair" in lowered and "hairback" not in lowered
    is_face_detail = "_face_00_skin" in lowered or any(
        token in lowered for token in ("eye", "brow", "mouth", "eyeline")
    )
    return is_front_hair or is_face_detail


def role_for_category(category):
    return {
        "body": unreal.ShigureShaderMaterialRole.BODY,
        "skin": unreal.ShigureShaderMaterialRole.SKIN,
        "face": unreal.ShigureShaderMaterialRole.FACE,
        "hair": unreal.ShigureShaderMaterialRole.HAIR,
        "eye": unreal.ShigureShaderMaterialRole.EYE,
    }[category]


def category_for_role(role):
    return {
        unreal.ShigureShaderMaterialRole.BODY: "body",
        unreal.ShigureShaderMaterialRole.SKIN: "skin",
        unreal.ShigureShaderMaterialRole.FACE: "face",
        unreal.ShigureShaderMaterialRole.HAIR: "hair",
        unreal.ShigureShaderMaterialRole.EYE: "eye",
    }.get(role)


def profile_rule_maps(profile):
    by_slot = {}
    by_material = {}
    for rule in profile.get_editor_property("material_rules"):
        slot_name = str(rule.get_editor_property("slot_name")).lower()
        material_name = str(rule.get_editor_property("material_name")).lower()
        if slot_name and slot_name != "none":
            by_slot[slot_name] = rule
        if material_name and material_name != "none":
            by_material[material_name] = rule
    return by_slot, by_material


def find_profile_rule(profile, slot_name, material_name):
    by_slot, by_material = profile_rule_maps(profile)
    return (
        by_slot.get(str(slot_name).lower())
        or by_material.get(str(material_name).lower())
    )


def resolve_material_category(profile, slot_name, material_name):
    rule = find_profile_rule(profile, slot_name, material_name)
    if rule:
        category = category_for_role(rule.get_editor_property("role"))
        if category:
            return category
    if profile.get_editor_property("use_automatic_material_fallback"):
        return classify_material(material_name, slot_name)
    return "body"


def load_or_create_character_profile(asset_tools, source_mesh):
    profile = unreal.load_asset(CHARACTER_PROFILE_ASSET)
    if PROFILE_ASSET_OVERRIDE and not profile:
        raise RuntimeError(
            f"SHIGURE_CHARACTER_PROFILE does not exist: {CHARACTER_PROFILE_ASSET}"
        )

    created = False
    if not profile:
        profile_name = CHARACTER_PROFILE_ASSET.rsplit("/", 1)[-1]
        profile_path = CHARACTER_PROFILE_ASSET.rsplit("/", 1)[0]
        unreal.EditorAssetLibrary.make_directory(profile_path)
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.ShigureShaderCharacterProfile)
        profile = asset_tools.create_asset(
            profile_name,
            profile_path,
            unreal.ShigureShaderCharacterProfile,
            factory,
        )
        if not profile:
            raise RuntimeError(f"Could not create Character Profile: {CHARACTER_PROFILE_ASSET}")
        created = True

    if not isinstance(profile, unreal.ShigureShaderCharacterProfile):
        raise RuntimeError(
            f"Character Profile has the wrong asset class: {CHARACTER_PROFILE_ASSET}"
        )

    rules = list(profile.get_editor_property("material_rules"))
    existing_slots = {
        str(rule.get_editor_property("slot_name")).lower()
        for rule in rules
        if str(rule.get_editor_property("slot_name")).lower() not in ("", "none")
    }
    existing_materials = {
        str(rule.get_editor_property("material_name")).lower()
        for rule in rules
        if str(rule.get_editor_property("material_name")).lower() not in ("", "none")
    }
    added = 0
    for source_slot in source_mesh.get_editor_property("materials"):
        slot_name = str(source_slot.get_editor_property("material_slot_name"))
        source_material = source_slot.get_editor_property("material_interface")
        material_name = source_material.get_name() if source_material else ""
        if (
            slot_name.lower() in existing_slots
            or (not created and material_name.lower() in existing_materials)
        ):
            continue
        rule = unreal.ShigureShaderMaterialRule()
        rule.set_editor_property("slot_name", slot_name)
        rule.set_editor_property("material_name", material_name)
        rule.set_editor_property(
            "role",
            role_for_category(classify_material(material_name, slot_name)),
        )
        rule.set_editor_property(
            "disable_shadow_casting",
            should_disable_shadow_casting(material_name, slot_name),
        )
        rules.append(rule)
        existing_slots.add(slot_name.lower())
        existing_materials.add(material_name.lower())
        added += 1

    if added:
        profile.set_editor_property("material_rules", rules)
    if created or added:
        unreal.EditorAssetLibrary.save_loaded_asset(profile, False)
    log(
        f"{'Created' if created else 'Loaded'} Character Profile "
        f"{profile.get_path_name()} ({len(rules)} rules, {added} added)"
    )
    return profile


def disable_local_face_shadow_casting(skeletal_mesh, profile):
    """Keep external shadow receiving while removing face-detail and front-hair self projection."""
    subsystem = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    materials = list(skeletal_mesh.get_editor_property("materials"))
    disabled_sections = 0
    lod_count = subsystem.get_lod_count(skeletal_mesh)
    for lod_index in range(lod_count):
        section_count = subsystem.get_num_sections(skeletal_mesh, lod_index)
        for section_index in range(section_count):
            material_index = subsystem.get_lod_material_slot(skeletal_mesh, lod_index, section_index)
            if material_index < 0 or material_index >= len(materials):
                continue
            slot = materials[material_index]
            material = slot.get_editor_property("material_interface")
            slot_name = str(slot.get_editor_property("material_slot_name"))
            material_name = material.get_name() if material else ""
            rule = find_profile_rule(profile, slot_name, material_name)
            if rule:
                disable_casting = rule.get_editor_property("disable_shadow_casting")
            elif profile.get_editor_property("use_automatic_material_fallback"):
                disable_casting = should_disable_shadow_casting(material_name, slot_name)
            else:
                disable_casting = False
            if not subsystem.set_section_cast_shadow(
                skeletal_mesh, lod_index, section_index, not disable_casting
            ):
                raise RuntimeError(
                    f"Could not set section shadow casting for LOD {lod_index} section {section_index}"
                )
            disabled_sections += 1 if disable_casting else 0
    log(f"Character Profile disabled shadow casting on {disabled_sections} section(s)")


def create_instances(masters, source_mesh, profile):
    source_materials = list(source_mesh.get_editor_property("materials"))
    source_to_target = {}
    for source_slot in source_materials:
        source_material = source_slot.get_editor_property("material_interface")
        if not source_material:
            continue
        source_path = source_material.get_path_name().split(".")[0]
        if not isinstance(source_material, unreal.MaterialInstanceConstant):
            log(f"Skipping non-constant source material {source_path}")
            continue

        source_name = source_material.get_name()
        slot_name = str(source_slot.get_editor_property("material_slot_name"))
        category = resolve_material_category(profile, slot_name, source_name)
        source_key = (source_path, category)
        if source_key in source_to_target:
            continue
        texture_names = parameter_names(source_material, "texture")
        vector_names = parameter_names(source_material, "vector")
        base_texture = first_texture(
            source_material, texture_names, ("mtoon_tex_MainTex", "gltf_tex_diffuse", "mtoon_MainTex")
        )
        normal_texture = first_texture(
            source_material, texture_names, ("mtoon_tex_BumpMap", "mtoon_tex_Normal", "mtoon_BumpMap")
        )
        emission_texture = first_texture(
            source_material, texture_names, ("mtoon_tex_EmissionMap", "mtoon_tex_Emissive", "mtoon_EmissionMap")
        )
        base_color = first_vector(
            source_material, vector_names, ("mtoon_Color", "gltf_basecolor"), unreal.LinearColor.WHITE
        )
        emission_color = first_vector(
            source_material, vector_names, ("mtoon_EmissionColor",), unreal.LinearColor.BLACK
        )
        if category in ("face", "skin"):
            skin_tint = unreal.LinearColor(1.0, 0.82, 0.76, 1.0)
            base_color = unreal.LinearColor(
                min(base_color.r * skin_tint.r, 1.0),
                min(base_color.g * skin_tint.g, 1.0),
                min(base_color.b * skin_tint.b, 1.0),
                base_color.a,
            )

        suffix = re.sub(r"[^A-Za-z0-9_]+", "_", source_name.removeprefix("MI_"))
        category_count = len(
            {
                resolve_material_category(
                    profile,
                    str(slot.get_editor_property("material_slot_name")),
                    slot.get_editor_property("material_interface").get_name(),
                )
                for slot in source_materials
                if slot.get_editor_property("material_interface")
                and slot.get_editor_property("material_interface").get_path_name().split(".")[0]
                == source_path
            }
        )
        category_suffix = f"_{category.capitalize()}" if category_count > 1 else ""
        target_name = f"MI_NPR_{suffix}{category_suffix}"
        target_path = f"{INSTANCE_PATH}/{target_name}"
        target_material = unreal.EditorAssetLibrary.duplicate_asset(source_path, target_path)
        if not target_material:
            raise RuntimeError(f"Could not duplicate {source_path}")
        unreal.MaterialEditingLibrary.set_material_instance_parent(target_material, masters[category])
        unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(
            target_material, "mtoon_Color", base_color
        )
        unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(
            target_material, "mtoon_EmissionColor", emission_color
        )
        if base_texture:
            unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(
                target_material, "mtoon_tex_MainTex", base_texture
            )
        if normal_texture:
            unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(
                target_material, "mtoon_tex_BumpMap", normal_texture
            )
        if emission_texture:
            unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(
                target_material, "mtoon_tex_EmissionMap", emission_texture
            )

        if category == "hair":
            unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                target_material, "NPR_HairPrimarySpecular", 0.0
            )
            unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                target_material, "NPR_HairSecondarySpecular", 0.0
            )
        elif category == "face":
            unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(
                target_material, "NPR_FaceShadowColor", unreal.LinearColor(0.80, 0.82, 0.86, 1.0)
            )
        elif category == "body":
            lowered = source_name.lower()
            if any(token in lowered for token in ("tops", "bottoms", "cloth", "shoes")):
                unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                    target_material, "NPR_Roughness", 0.88
                )
                unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(
                    target_material, "NPR_SpecularStrength", 0.0
                )

        unreal.MaterialEditingLibrary.update_material_instance(target_material)
        unreal.EditorAssetLibrary.save_loaded_asset(target_material, False)
        source_to_target[source_key] = target_material
        log(f"{category.upper():4s} {slot_name} -> {target_path}")
    return source_to_target


def create_character_mesh(source_mesh, source_to_target, profile):
    target_mesh = unreal.load_asset(TARGET_MESH_ASSET)
    if not target_mesh:
        target_mesh = unreal.EditorAssetLibrary.duplicate_asset(SOURCE_MESH_ASSET, TARGET_MESH_ASSET)
    if not target_mesh:
        raise RuntimeError(f"Could not duplicate {SOURCE_MESH_ASSET}")
    slots = list(target_mesh.get_editor_property("materials"))
    source_slots = list(source_mesh.get_editor_property("materials"))
    if len(slots) != len(source_slots):
        raise RuntimeError(
            f"Source/generated material-slot count changed ({len(source_slots)} vs {len(slots)}). "
            f"Delete {TARGET_MESH_ASSET} once, then rebuild."
        )
    assigned = 0
    for slot, source_slot in zip(slots, source_slots):
        source_material = source_slot.get_editor_property("material_interface")
        if not source_material:
            continue
        source_path = source_material.get_path_name().split(".")[0]
        slot_name = str(source_slot.get_editor_property("material_slot_name"))
        category = resolve_material_category(profile, slot_name, source_material.get_name())
        target_material = source_to_target.get((source_path, category))
        if target_material:
            slot.set_editor_property("material_interface", target_material)
            assigned += 1
    target_mesh.set_editor_property("materials", slots)
    disable_local_face_shadow_casting(target_mesh, profile)
    unreal.EditorAssetLibrary.save_loaded_asset(target_mesh, False)
    log(f"Created character mesh with {assigned}/{len(slots)} NPR slots")
    return target_mesh


def update_preview_level(target_mesh, profile):
    if not unreal.EditorAssetLibrary.does_asset_exist(PREVIEW_MAP):
        return 0
    unreal.EditorLoadingAndSavingUtils.load_map(PREVIEW_MAP)
    updated = 0
    accepted_meshes = {SOURCE_MESH_ASSET, TARGET_MESH_ASSET}
    actor_subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in actor_subsystem.get_all_level_actors():
        actor_tags = {str(tag) for tag in actor.get_editor_property("tags")}
        if "ShigureOriginal" in actor_tags:
            continue
        actor_updated = False
        existing = actor.get_components_by_class(unreal.ShigureShaderCharacterComponent)
        for component in actor.get_components_by_class(unreal.SkeletalMeshComponent):
            current = component.get_skeletal_mesh_asset()
            current_path = current.get_path_name().split(".")[0] if current else ""
            component_name = component.get_name().lower()
            is_auxiliary_component = (
                "outline" in component_name or "facefeatureoverlay" in component_name
            )
            if not is_auxiliary_component and current and current_path in accepted_meshes:
                actor.modify()
                component.modify()
                component.set_skeletal_mesh(target_mesh)
                actor_updated = True
                updated += 1
        if actor_updated:
            renderer = existing[0] if existing else unreal.ShigureShaderBlueprintLibrary.add_renderer_component(actor)
            if renderer:
                renderer.modify()
                renderer.set_editor_property("character_profile", profile)
                renderer.set_editor_property("outline_width", 0.16)
                renderer.set_editor_property("warm_cool_blend", 0.58)
                renderer.set_editor_property(
                    "outline_material",
                    unreal.load_asset(f"{PLUGIN_MATERIAL_PATH}/M_NPR_Outline"),
                )
                renderer.rebuild_renderer()
    if updated:
        unreal.EditorLevelLibrary.save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log(f"Updated {updated} placed VRM component(s) and installed the runtime renderer")
    return updated


def main():
    if not SOURCE_MESH_ASSET:
        raise RuntimeError(
            "Set SHIGURE_SOURCE_MESH_ASSET to a project-local Skeletal Mesh asset path."
        )
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    source_mesh = unreal.load_asset(SOURCE_MESH_ASSET)
    if not source_mesh:
        raise RuntimeError(f"Source mesh not found: {SOURCE_MESH_ASSET}")
    profile = load_or_create_character_profile(asset_tools, source_mesh)
    # Keep the generated Skeletal Mesh package stable so actors in saved maps do
    # not lose their asset reference during a material-only rebuild.
    unreal.EditorAssetLibrary.make_directory(MODEL_ROOT)
    clear_generated_directory(INSTANCE_PATH)
    unreal.EditorAssetLibrary.make_directory(CHARACTER_PATH)

    body_defaults = {
        "warm_cool": 0.52, "ramp_row": 0.375, "shadow_edge": 0.50,
        "shadow_softness": 0.140, "shadow_strength": 0.30, "toon_strength": 0.06, "matte_shadow": 0.42, "roughness": 0.88,
        "specular": 0.0, "metallic": 0.0, "ao": 0.44, "rim": 0.0,
        "color_density": 0.32, "saturation": 1.04, "rim_color": (0.24, 0.42, 0.70, 1.0), "shadow_receive": 0.68,
    }
    skin_defaults = {
        "warm_cool": 0.68, "ramp_row": 0.125, "shadow_edge": 0.49,
        "shadow_softness": 0.175, "shadow_strength": 0.18, "toon_strength": 0.04, "matte_shadow": 0.26, "roughness": 0.90,
        "specular": 0.0, "metallic": 0.0, "ao": 0.30, "rim": 0.0,
        "color_density": 0.24, "saturation": 1.02, "rim_color": (0.34, 0.37, 0.48, 1.0), "shadow_receive": 0.60,
    }
    required_plugin_assets = (
        WARM_RAMP_ASSET,
        COOL_RAMP_ASSET,
        f"{PLUGIN_MATERIAL_PATH}/M_NPR_Body",
        f"{PLUGIN_MATERIAL_PATH}/M_NPR_Skin",
        f"{PLUGIN_MATERIAL_PATH}/M_NPR_Face",
        f"{PLUGIN_MATERIAL_PATH}/M_NPR_Hair",
        f"{PLUGIN_MATERIAL_PATH}/M_NPR_Eye",
        f"{PLUGIN_MATERIAL_PATH}/M_NPR_FaceFeatureOverlay",
        f"{PLUGIN_MATERIAL_PATH}/M_NPR_Outline",
    )
    # Do not implicitly rebuild shared plugin assets while processing another
    # character. Newly written plugin packages are not always present in the
    # next commandlet's cached Asset Registry on UE 5.5, which can otherwise
    # mis-detect them as missing and collide with the files on disk.
    rebuild_plugin_assets = REBUILD_PLUGIN_ASSETS
    if rebuild_plugin_assets:
        for generated_directory in (PLUGIN_MATERIAL_PATH, PLUGIN_TEXTURE_PATH):
            clear_generated_directory(generated_directory)
        import_ramp(asset_tools, "NPR_Ramp_Warm.png")
        import_ramp(asset_tools, "NPR_Ramp_Cool.png")
        masters = {
            "body": create_body_master(asset_tools, "M_NPR_Body", body_defaults),
            "skin": create_body_master(asset_tools, "M_NPR_Skin", skin_defaults),
            "face": create_face_master(asset_tools),
            "hair": create_hair_master(asset_tools),
            "eye": create_eye_master(asset_tools),
        }
        create_outline_master(asset_tools)
        create_face_feature_overlay_master(asset_tools)
    else:
        masters = {
            "body": unreal.load_asset(f"{PLUGIN_MATERIAL_PATH}/M_NPR_Body"),
            "skin": unreal.load_asset(f"{PLUGIN_MATERIAL_PATH}/M_NPR_Skin"),
            "face": unreal.load_asset(f"{PLUGIN_MATERIAL_PATH}/M_NPR_Face"),
            "hair": unreal.load_asset(f"{PLUGIN_MATERIAL_PATH}/M_NPR_Hair"),
            "eye": unreal.load_asset(f"{PLUGIN_MATERIAL_PATH}/M_NPR_Eye"),
        }
        missing_plugin_assets = [
            asset_path for asset_path in required_plugin_assets
            if not unreal.load_asset(asset_path)
        ]
        if any(not material for material in masters.values()) or missing_plugin_assets:
            raise RuntimeError(
                "Shared ShigureShader assets are missing. Re-run once with "
                f"SHIGURE_REBUILD_PLUGIN_ASSETS=1. Missing: {missing_plugin_assets}"
            )
        log("Reusing shared plugin materials; only this character's generated assets will change")

    source_to_target = create_instances(masters, source_mesh, profile)
    target_mesh = create_character_mesh(source_mesh, source_to_target, profile)
    if UPDATE_PLACED_ACTORS:
        updated = update_preview_level(target_mesh, profile)
    else:
        updated = 0
        log("Skipped placed-actor updates (set SHIGURE_UPDATE_PLACED_ACTORS=1 to opt in)")
    unreal.EditorAssetLibrary.save_directory(PLUGIN_ROOT, False, True)
    unreal.EditorAssetLibrary.save_directory(PROJECT_ROOT, False, True)
    unreal.EditorAssetLibrary.save_directory(PROFILE_ROOT, False, True)
    log(
        f"DONE: {len(source_to_target)} instances, {updated} placed mesh component(s), "
        f"profile {profile.get_path_name()}"
    )


main()
