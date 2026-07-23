#pragma once

#include "Components/ActorComponent.h"
#include "ShigureShaderCharacterComponent.generated.h"

class ADirectionalLight;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UShigureShaderCharacterProfile;
class USkeletalMeshComponent;

UCLASS(ClassGroup=(Rendering), meta=(BlueprintSpawnableComponent), DisplayName="Shigure Shader Character")
class SHIGURESHADER_API UShigureShaderCharacterComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UShigureShaderCharacterComponent();

	virtual void OnRegister() override;
	virtual void OnUnregister() override;
	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	UFUNCTION(BlueprintCallable, CallInEditor, Category="Shigure Shader")
	void RebuildRenderer();

	UFUNCTION(BlueprintCallable, Category="Shigure Shader")
	void RefreshLighting();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Target")
	TObjectPtr<USkeletalMeshComponent> TargetMesh;

	/** Optional persistent per-character slot mapping and head-axis configuration. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Target")
	TObjectPtr<UShigureShaderCharacterProfile> CharacterProfile;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Lighting")
	TObjectPtr<ADirectionalLight> KeyLight;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Lighting")
	bool bAutoFindDirectionalLight = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Lighting")
	FVector DefaultLightDirectionWS = FVector(0.55, -0.45, 0.70);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Lighting", meta=(ClampMin="0.0", ClampMax="1.0"))
	float WarmCoolBlend = 0.62f;

	/** Trace from the head toward the key light so the flat face still respects world occlusion. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Lighting")
	bool bTraceEnvironmentVisibility = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Lighting", meta=(ClampMin="100.0", UIMin="1000.0", UIMax="500000.0"))
	float EnvironmentTraceDistance = 200000.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Lighting", meta=(ClampMin="0.0", UIMin="0.0", UIMax="30.0"))
	float EnvironmentTraceRadius = 8.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Lighting", meta=(ClampMin="0.0", UIMin="0.0", UIMax="30.0"))
	float EnvironmentVisibilityInterpSpeed = 10.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Face")
	FVector HeadForwardLocal = FVector(0.0, -1.0, 0.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Face")
	FVector HeadRightLocal = FVector(1.0, 0.0, 0.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Face")
	FVector HeadUpLocal = FVector(0.0, 0.0, 1.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Face")
	bool bUseHeadSocketRotation = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Face")
	FName HeadSocketName = TEXT("head");

	/** Draw eyes, eyelines, and brows softly over front hair without changing the hair material. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Face Overlay")
	bool bEnableFaceFeatureOverlay = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Face Overlay", meta=(ClampMin="0.0", ClampMax="1.0"))
	float FaceFeatureOverlayOpacity = 0.68f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Face Overlay")
	TSoftObjectPtr<UMaterialInterface> FaceFeatureOverlayMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Outline")
	bool bEnableOutline = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Outline", meta=(ClampMin="0.0", ClampMax="5.0"))
	float OutlineWidth = 0.16f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Outline")
	FLinearColor OutlineColor = FLinearColor(0.040f, 0.052f, 0.078f, 1.0f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Shigure Shader|Outline")
	TSoftObjectPtr<UMaterialInterface> OutlineMaterial;

private:
	void ResolveTargetMesh();
	void ResolveKeyLight();
	void EnsureDynamicMaterials();
	void EnsureOutlineMesh();
	void DestroyOutlineMesh();
	void EnsureFaceFeatureOverlayMesh();
	void DestroyFaceFeatureOverlayMesh();
	FTransform GetHeadReferenceTransform() const;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> DynamicMaterials;

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> OutlineMesh;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> OutlineDynamicMaterials;

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> FaceFeatureOverlayMesh;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> FaceFeatureOverlayDynamicMaterials;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInterface>> FaceFeatureOverlaySourceMaterials;

	float SmoothedEnvironmentVisibility = 1.0f;
};
