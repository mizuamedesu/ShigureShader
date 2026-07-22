#include "ShigureShaderMaterialLibrary.h"

#include "MaterialEditingLibrary.h"
#include "EditorFramework/AssetImportData.h"
#include "Engine/Texture.h"
#include "Materials/Material.h"
#include "Materials/MaterialExpression.h"

bool UShigureShaderMaterialLibrary::ConnectWorldPositionOffset(
	UMaterial* Material,
	UMaterialExpression* Expression,
	const FString& OutputName)
{
	if (!IsValid(Material) || !IsValid(Expression))
	{
		return false;
	}

	return UMaterialEditingLibrary::ConnectMaterialProperty(Expression, OutputName, MP_WorldPositionOffset);
}

bool UShigureShaderMaterialLibrary::ClearTextureImportMetadata(UTexture* Texture)
{
	if (!IsValid(Texture))
	{
		return false;
	}

	Texture->Modify();
	Texture->AssetImportData = NewObject<UAssetImportData>(Texture, NAME_None, RF_Transactional);
	Texture->MarkPackageDirty();
	return true;
}
