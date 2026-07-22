#include "ShigureShaderModule.h"

#include "Interfaces/IPluginManager.h"
#include "Misc/Paths.h"
#include "ShaderCore.h"

void FShigureShaderModule::StartupModule()
{
	const TSharedPtr<IPlugin> Plugin = IPluginManager::Get().FindPlugin(TEXT("ShigureShader"));
	if (!Plugin.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("ShigureShader plugin descriptor could not be located."));
		return;
	}

	const FString ShaderDirectory = FPaths::Combine(Plugin->GetBaseDir(), TEXT("Shaders"));
	AddShaderSourceDirectoryMapping(TEXT("/Plugin/ShigureShader"), ShaderDirectory);
}

void FShigureShaderModule::ShutdownModule()
{
}

IMPLEMENT_MODULE(FShigureShaderModule, ShigureShader)
