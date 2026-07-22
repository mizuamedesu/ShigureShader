#pragma once

#include "Modules/ModuleManager.h"

class FShigureShaderModule final : public IModuleInterface
{
public:
	virtual void StartupModule() override;
	virtual void ShutdownModule() override;
};
