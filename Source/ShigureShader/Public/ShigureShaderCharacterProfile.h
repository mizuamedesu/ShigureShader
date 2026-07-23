#pragma once

#include "Engine/DataAsset.h"
#include "ShigureShaderCharacterProfile.generated.h"

UENUM(BlueprintType)
enum class EShigureShaderMaterialRole : uint8
{
	Auto UMETA(DisplayName="Auto Detect"),
	Body UMETA(DisplayName="Body / Cloth"),
	Skin UMETA(DisplayName="Skin"),
	Face UMETA(DisplayName="Face Skin"),
	Hair UMETA(DisplayName="Hair"),
	Eye UMETA(DisplayName="Eye / Face Detail"),
};

USTRUCT(BlueprintType)
struct SHIGURESHADER_API FShigureShaderMaterialRule
{
	GENERATED_BODY()

	/** Exact Skeletal Mesh material-slot name. This is the primary stable key. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Material")
	FName SlotName;

	/** Original material asset name, retained as a fallback when slot names change. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Material")
	FName MaterialName;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Material")
	EShigureShaderMaterialRole Role = EShigureShaderMaterialRole::Auto;

	/** Disable this section as a shadow caster while it continues receiving world shadows. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shadow")
	bool bDisableShadowCasting = false;
};

/** Per-character slot mapping and head-axis settings kept outside regenerated assets. */
UCLASS(BlueprintType)
class SHIGURESHADER_API UShigureShaderCharacterProfile : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Materials")
	TArray<FShigureShaderMaterialRule> MaterialRules;

	/** Use name-based detection only for slots which have no explicit usable rule. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Materials")
	bool bUseAutomaticMaterialFallback = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Head")
	FName HeadSocketName = TEXT("head");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Head")
	bool bUseHeadSocketRotation = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Head")
	FVector HeadForwardLocal = FVector(0.0, -1.0, 0.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Head")
	FVector HeadRightLocal = FVector(1.0, 0.0, 0.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Head")
	FVector HeadUpLocal = FVector(0.0, 0.0, 1.0);
};
