#pragma once

#include "Kismet/BlueprintFunctionLibrary.h"
#include "ShigureShaderMaterialLibrary.generated.h"

class UMaterial;
class UMaterialExpression;
class UTexture;

UCLASS()
class SHIGURESHADEREDITOR_API UShigureShaderMaterialLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Connects an expression to WPO, which UE 5.5 does not expose in its Python MaterialProperty enum. */
	UFUNCTION(BlueprintCallable, Category="Shigure Shader|Editor")
	static bool ConnectWorldPositionOffset(
		UMaterial* Material,
		UMaterialExpression* Expression,
		const FString& OutputName = TEXT(""));

	/** Replaces importer metadata so distributable ramp assets contain no local source path. */
	UFUNCTION(BlueprintCallable, Category="Shigure Shader|Editor")
	static bool ClearTextureImportMetadata(UTexture* Texture);
};
