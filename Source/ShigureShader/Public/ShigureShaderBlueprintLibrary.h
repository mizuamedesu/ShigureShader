#pragma once

#include "Kismet/BlueprintFunctionLibrary.h"
#include "ShigureShaderBlueprintLibrary.generated.h"

class AActor;
class UShigureShaderCharacterComponent;

UCLASS()
class SHIGURESHADER_API UShigureShaderBlueprintLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category="Shigure Shader", meta=(DefaultToSelf="Actor"))
	static UShigureShaderCharacterComponent* AddRendererComponent(AActor* Actor);
};
