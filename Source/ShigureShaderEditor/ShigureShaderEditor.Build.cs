using UnrealBuildTool;

public class ShigureShaderEditor : ModuleRules
{
    public ShigureShaderEditor(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(new[]
        {
            "Core",
            "CoreUObject",
            "Engine"
        });

        PrivateDependencyModuleNames.AddRange(new[]
        {
            "ShigureShader",
            "MaterialEditor",
            "UnrealEd"
        });
    }
}
