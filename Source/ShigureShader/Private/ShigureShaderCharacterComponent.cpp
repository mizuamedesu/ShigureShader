#include "ShigureShaderCharacterComponent.h"

#include "CollisionQueryParams.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/LightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "ShigureShaderCharacterProfile.h"

namespace ShigureShader
{
	static const FName OutlineComponentTag(TEXT("ShigureShaderOutline"));
	static const FName FaceFeatureOverlayComponentTag(TEXT("ShigureShaderFaceFeatureOverlay"));
	static const FName OriginalComparisonActorTag(TEXT("ShigureOriginal"));
	static const FName LightDirectionParameter(TEXT("NPR_LightDirectionWS"));
	static const FName HeadForwardParameter(TEXT("NPR_HeadForwardWS"));
	static const FName HeadRightParameter(TEXT("NPR_HeadRightWS"));
	static const FName HeadUpParameter(TEXT("NPR_HeadUpWS"));
	static const FName WarmCoolParameter(TEXT("NPR_WarmCoolBlend"));
	static const FName EnvironmentVisibilityParameter(TEXT("NPR_EnvironmentVisibility"));
	static const FName OutlineWidthParameter(TEXT("NPR_OutlineWidth"));
	static const FName OutlineColorParameter(TEXT("NPR_OutlineColor"));
	static const FName OutlineEnabledParameter(TEXT("NPR_OutlineEnabled"));
	static const FName FaceFeatureOverlayOpacityParameter(TEXT("NPR_FaceFeatureOverlayOpacity"));

	static bool IsOutlineComponent(const USkeletalMeshComponent* Component)
	{
		return IsValid(Component)
			&& (Component->ComponentHasTag(OutlineComponentTag)
				|| Component->GetName().Contains(TEXT("Outline")));
	}

	static bool IsFaceFeatureOverlayComponent(const USkeletalMeshComponent* Component)
	{
		return IsValid(Component)
			&& (Component->ComponentHasTag(FaceFeatureOverlayComponentTag)
				|| Component->GetName().Contains(TEXT("FaceFeatureOverlay")));
	}

	static bool IsAuxiliaryComponent(const USkeletalMeshComponent* Component)
	{
		return IsOutlineComponent(Component) || IsFaceFeatureOverlayComponent(Component);
	}

	static bool IsOriginalComparisonActor(const UActorComponent* Component)
	{
		const AActor* Owner = IsValid(Component) ? Component->GetOwner() : nullptr;
		return IsValid(Owner) && Owner->ActorHasTag(OriginalComparisonActorTag);
	}

	static bool ShouldRenderFaceFeatureOverlayForSlot(
		const USkeletalMesh* SkeletalMesh,
		const int32 MaterialIndex,
		const UMaterialInterface* SourceMaterial)
	{
		FString SearchName;
		if (IsValid(SkeletalMesh) && SkeletalMesh->GetMaterials().IsValidIndex(MaterialIndex))
		{
			SearchName += SkeletalMesh->GetMaterials()[MaterialIndex].MaterialSlotName.ToString();
		}
		if (IsValid(SourceMaterial))
		{
			SearchName += TEXT(" ");
			SearchName += SourceMaterial->GetName();
		}

		SearchName.ToLowerInline();
		return SearchName.Contains(TEXT("eye"))
			|| SearchName.Contains(TEXT("brow"))
			|| SearchName.Contains(TEXT("lash"));
	}

	static bool ShouldRenderOutlineForSlot(const USkeletalMesh* SkeletalMesh, const int32 MaterialIndex)
	{
		if (!IsValid(SkeletalMesh) || !SkeletalMesh->GetMaterials().IsValidIndex(MaterialIndex))
		{
			return true;
		}

		const FString SlotName = SkeletalMesh->GetMaterials()[MaterialIndex].MaterialSlotName.ToString().ToLower();
		return !SlotName.Contains(TEXT("eye"))
			&& !SlotName.Contains(TEXT("brow"))
			&& !SlotName.Contains(TEXT("mouth"))
			&& !SlotName.Contains(TEXT("eyeline"));
	}
}

UShigureShaderCharacterComponent::UShigureShaderCharacterComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = true;
	bTickInEditor = true;
	OutlineMaterial = TSoftObjectPtr<UMaterialInterface>(
		FSoftObjectPath(TEXT("/ShigureShader/Materials/M_NPR_Outline.M_NPR_Outline")));
	FaceFeatureOverlayMaterial = TSoftObjectPtr<UMaterialInterface>(
		FSoftObjectPath(TEXT("/ShigureShader/Materials/M_NPR_FaceFeatureOverlay.M_NPR_FaceFeatureOverlay")));
}

void UShigureShaderCharacterComponent::OnRegister()
{
	Super::OnRegister();
	if (ShigureShader::IsOriginalComparisonActor(this))
	{
		SetComponentTickEnabled(false);
		return;
	}
	RebuildRenderer();
}

void UShigureShaderCharacterComponent::OnUnregister()
{
	DynamicMaterials.Reset();
	OutlineDynamicMaterials.Reset();
	FaceFeatureOverlayDynamicMaterials.Reset();
	FaceFeatureOverlaySourceMaterials.Reset();
	OutlineMesh = nullptr;
	FaceFeatureOverlayMesh = nullptr;
	Super::OnUnregister();
}

void UShigureShaderCharacterComponent::BeginPlay()
{
	Super::BeginPlay();
	if (ShigureShader::IsOriginalComparisonActor(this))
	{
		SetComponentTickEnabled(false);
		return;
	}
	RebuildRenderer();
}

void UShigureShaderCharacterComponent::TickComponent(
	float DeltaTime,
	ELevelTick TickType,
	FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (ShigureShader::IsOriginalComparisonActor(this))
	{
		return;
	}
	RefreshLighting();
}

void UShigureShaderCharacterComponent::ResolveTargetMesh()
{
	if (IsValid(TargetMesh) && !ShigureShader::IsAuxiliaryComponent(TargetMesh))
	{
		return;
	}

	TargetMesh = nullptr;
	if (AActor* Owner = GetOwner())
	{
		TInlineComponentArray<USkeletalMeshComponent*> MeshComponents(Owner);
		for (USkeletalMeshComponent* Candidate : MeshComponents)
		{
			if (IsValid(Candidate) && !ShigureShader::IsAuxiliaryComponent(Candidate))
			{
				TargetMesh = Candidate;
				break;
			}
		}
	}
}

void UShigureShaderCharacterComponent::ResolveKeyLight()
{
	if (IsValid(KeyLight) || !bAutoFindDirectionalLight || !GetWorld())
	{
		return;
	}

	float BrightestIntensity = -1.0f;
	for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
	{
		ADirectionalLight* Candidate = *It;
		if (!IsValid(Candidate) || !Candidate->GetLightComponent())
		{
			continue;
		}

		const float CandidateIntensity = Candidate->GetLightComponent()->Intensity;
		if (CandidateIntensity > BrightestIntensity)
		{
			BrightestIntensity = CandidateIntensity;
			KeyLight = Candidate;
		}
	}
}

void UShigureShaderCharacterComponent::EnsureDynamicMaterials()
{
	if (!IsValid(TargetMesh))
	{
		return;
	}

	const int32 MaterialCount = TargetMesh->GetNumMaterials();
	bool bNeedsRebuild = DynamicMaterials.Num() != MaterialCount;
	if (!bNeedsRebuild)
	{
		for (int32 Index = 0; Index < MaterialCount; ++Index)
		{
			if (TargetMesh->GetMaterial(Index) != DynamicMaterials[Index])
			{
				bNeedsRebuild = true;
				break;
			}
		}
	}

	if (!bNeedsRebuild)
	{
		return;
	}

	DynamicMaterials.Reset(MaterialCount);
	for (int32 Index = 0; Index < MaterialCount; ++Index)
	{
		UMaterialInterface* SourceMaterial = TargetMesh->GetMaterial(Index);
		if (!IsValid(SourceMaterial))
		{
			DynamicMaterials.Add(nullptr);
			continue;
		}

		if (UMaterialInstanceDynamic* ExistingDynamic = Cast<UMaterialInstanceDynamic>(SourceMaterial))
		{
			DynamicMaterials.Add(ExistingDynamic);
			continue;
		}

		UMaterialInstanceDynamic* DynamicMaterial = UMaterialInstanceDynamic::Create(SourceMaterial, this);
		TargetMesh->SetMaterial(Index, DynamicMaterial);
		DynamicMaterials.Add(DynamicMaterial);
	}
}

void UShigureShaderCharacterComponent::EnsureOutlineMesh()
{
	if (!bEnableOutline || !IsValid(TargetMesh) || !TargetMesh->GetSkeletalMeshAsset())
	{
		DestroyOutlineMesh();
		return;
	}

	AActor* Owner = GetOwner();
	if (!IsValid(Owner))
	{
		return;
	}

	if (!IsValid(OutlineMesh))
	{
		TInlineComponentArray<USkeletalMeshComponent*> MeshComponents(Owner);
		for (USkeletalMeshComponent* Candidate : MeshComponents)
		{
			if (ShigureShader::IsOutlineComponent(Candidate))
			{
				OutlineMesh = Candidate;
				OutlineMesh->ComponentTags.AddUnique(ShigureShader::OutlineComponentTag);
				break;
			}
		}
	}

	if (!IsValid(OutlineMesh))
	{
		OutlineMesh = NewObject<USkeletalMeshComponent>(Owner, TEXT("ShigureShaderOutlineMesh"), RF_Transactional);
		OutlineMesh->CreationMethod = EComponentCreationMethod::Instance;
		OutlineMesh->ComponentTags.AddUnique(ShigureShader::OutlineComponentTag);
		Owner->AddInstanceComponent(OutlineMesh);
		OutlineMesh->SetupAttachment(TargetMesh);
		OutlineMesh->RegisterComponent();
	}

	OutlineMesh->SetSkeletalMeshAsset(TargetMesh->GetSkeletalMeshAsset());
	OutlineMesh->SetLeaderPoseComponent(TargetMesh, true, false);
	OutlineMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	OutlineMesh->SetGenerateOverlapEvents(false);
	OutlineMesh->SetCastShadow(false);
	OutlineMesh->SetReceivesDecals(false);
	OutlineMesh->SetRenderCustomDepth(false);
	OutlineMesh->SetVisibility(true, true);
	OutlineMesh->SetHiddenInGame(false);

	UMaterialInterface* LoadedOutlineMaterial = OutlineMaterial.LoadSynchronous();
	if (!IsValid(LoadedOutlineMaterial))
	{
		return;
	}

	const int32 MaterialCount = TargetMesh->GetNumMaterials();
	if (OutlineDynamicMaterials.Num() != MaterialCount)
	{
		OutlineDynamicMaterials.Reset(MaterialCount);
		for (int32 Index = 0; Index < MaterialCount; ++Index)
		{
			UMaterialInstanceDynamic* DynamicOutline = UMaterialInstanceDynamic::Create(LoadedOutlineMaterial, this);
			OutlineMesh->SetMaterial(Index, DynamicOutline);
			OutlineDynamicMaterials.Add(DynamicOutline);
		}
	}

	for (int32 Index = 0; Index < OutlineDynamicMaterials.Num(); ++Index)
	{
		UMaterialInstanceDynamic* DynamicOutline = OutlineDynamicMaterials[Index];
		if (IsValid(DynamicOutline))
		{
			DynamicOutline->SetScalarParameterValue(ShigureShader::OutlineWidthParameter, OutlineWidth);
			DynamicOutline->SetVectorParameterValue(ShigureShader::OutlineColorParameter, OutlineColor);
			DynamicOutline->SetScalarParameterValue(
				ShigureShader::OutlineEnabledParameter,
				ShigureShader::ShouldRenderOutlineForSlot(TargetMesh->GetSkeletalMeshAsset(), Index) ? 1.0f : 0.0f);
		}
	}
}

void UShigureShaderCharacterComponent::DestroyOutlineMesh()
{
	OutlineDynamicMaterials.Reset();
	AActor* Owner = GetOwner();
	if (IsValid(Owner))
	{
		TInlineComponentArray<USkeletalMeshComponent*> MeshComponents(Owner);
		for (USkeletalMeshComponent* Candidate : MeshComponents)
		{
			if (ShigureShader::IsOutlineComponent(Candidate))
			{
				Candidate->DestroyComponent();
			}
		}
	}
	else if (IsValid(OutlineMesh))
	{
		OutlineMesh->DestroyComponent();
	}
	OutlineMesh = nullptr;
}

void UShigureShaderCharacterComponent::EnsureFaceFeatureOverlayMesh()
{
	if (!bEnableFaceFeatureOverlay || !IsValid(TargetMesh) || !TargetMesh->GetSkeletalMeshAsset())
	{
		DestroyFaceFeatureOverlayMesh();
		return;
	}

	AActor* Owner = GetOwner();
	if (!IsValid(Owner))
	{
		return;
	}

	if (!IsValid(FaceFeatureOverlayMesh))
	{
		TInlineComponentArray<USkeletalMeshComponent*> MeshComponents(Owner);
		for (USkeletalMeshComponent* Candidate : MeshComponents)
		{
			if (ShigureShader::IsFaceFeatureOverlayComponent(Candidate))
			{
				FaceFeatureOverlayMesh = Candidate;
				FaceFeatureOverlayMesh->ComponentTags.AddUnique(ShigureShader::FaceFeatureOverlayComponentTag);
				break;
			}
		}
	}

	if (!IsValid(FaceFeatureOverlayMesh))
	{
		FaceFeatureOverlayMesh = NewObject<USkeletalMeshComponent>(
			Owner,
			TEXT("ShigureShaderFaceFeatureOverlayMesh"),
			RF_Transactional);
		FaceFeatureOverlayMesh->CreationMethod = EComponentCreationMethod::Instance;
		FaceFeatureOverlayMesh->ComponentTags.AddUnique(ShigureShader::FaceFeatureOverlayComponentTag);
		Owner->AddInstanceComponent(FaceFeatureOverlayMesh);
		FaceFeatureOverlayMesh->SetupAttachment(TargetMesh);
		FaceFeatureOverlayMesh->RegisterComponent();
	}

	FaceFeatureOverlayMesh->SetSkeletalMeshAsset(TargetMesh->GetSkeletalMeshAsset());
	FaceFeatureOverlayMesh->SetLeaderPoseComponent(TargetMesh, true, false);
	FaceFeatureOverlayMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FaceFeatureOverlayMesh->SetGenerateOverlapEvents(false);
	FaceFeatureOverlayMesh->SetCastShadow(false);
	FaceFeatureOverlayMesh->SetReceivesDecals(false);
	FaceFeatureOverlayMesh->SetRenderCustomDepth(false);
	FaceFeatureOverlayMesh->SetTranslucentSortPriority(10);
	FaceFeatureOverlayMesh->SetVisibility(true, true);
	FaceFeatureOverlayMesh->SetHiddenInGame(false);

	UMaterialInterface* LoadedOverlayMaterial = FaceFeatureOverlayMaterial.LoadSynchronous();
	if (!IsValid(LoadedOverlayMaterial))
	{
		return;
	}

	const int32 MaterialCount = TargetMesh->GetNumMaterials();
	bool bNeedsMaterialRebuild = FaceFeatureOverlayDynamicMaterials.Num() != MaterialCount
		|| FaceFeatureOverlaySourceMaterials.Num() != MaterialCount;
	if (!bNeedsMaterialRebuild)
	{
		for (int32 Index = 0; Index < MaterialCount; ++Index)
		{
			if (FaceFeatureOverlaySourceMaterials[Index] != TargetMesh->GetMaterial(Index))
			{
				bNeedsMaterialRebuild = true;
				break;
			}
		}
	}

	if (!bNeedsMaterialRebuild)
	{
		return;
	}

	FaceFeatureOverlayDynamicMaterials.Reset(MaterialCount);
	FaceFeatureOverlaySourceMaterials.Reset(MaterialCount);
	for (int32 Index = 0; Index < MaterialCount; ++Index)
	{
		UMaterialInterface* SourceMaterial = TargetMesh->GetMaterial(Index);
		UMaterialInstanceDynamic* DynamicOverlay = UMaterialInstanceDynamic::Create(LoadedOverlayMaterial, this);
		const bool bIsFaceFeature = ShigureShader::ShouldRenderFaceFeatureOverlayForSlot(
			TargetMesh->GetSkeletalMeshAsset(), Index, SourceMaterial);

		if (bIsFaceFeature && IsValid(SourceMaterial))
		{
			// The generated NPR instances retain the VRM texture parameter names, so
			// this copies the eye/brow texture, tint, and emission without touching the model.
			DynamicOverlay->K2_CopyMaterialInstanceParameters(SourceMaterial, false);
		}
		DynamicOverlay->SetScalarParameterValue(
			ShigureShader::FaceFeatureOverlayOpacityParameter,
			bIsFaceFeature ? FaceFeatureOverlayOpacity : 0.0f);

		FaceFeatureOverlayMesh->SetMaterial(Index, DynamicOverlay);
		FaceFeatureOverlayDynamicMaterials.Add(DynamicOverlay);
		FaceFeatureOverlaySourceMaterials.Add(SourceMaterial);
	}
}

void UShigureShaderCharacterComponent::DestroyFaceFeatureOverlayMesh()
{
	FaceFeatureOverlayDynamicMaterials.Reset();
	FaceFeatureOverlaySourceMaterials.Reset();
	AActor* Owner = GetOwner();
	if (IsValid(Owner))
	{
		TInlineComponentArray<USkeletalMeshComponent*> MeshComponents(Owner);
		for (USkeletalMeshComponent* Candidate : MeshComponents)
		{
			if (ShigureShader::IsFaceFeatureOverlayComponent(Candidate))
			{
				Candidate->DestroyComponent();
			}
		}
	}
	else if (IsValid(FaceFeatureOverlayMesh))
	{
		FaceFeatureOverlayMesh->DestroyComponent();
	}
	FaceFeatureOverlayMesh = nullptr;
}

FTransform UShigureShaderCharacterComponent::GetHeadReferenceTransform() const
{
	if (!IsValid(TargetMesh))
	{
		return FTransform::Identity;
	}

	const bool bEffectiveUseHeadSocketRotation = IsValid(CharacterProfile)
		? CharacterProfile->bUseHeadSocketRotation
		: bUseHeadSocketRotation;
	const FName EffectiveHeadSocketName = IsValid(CharacterProfile)
		? CharacterProfile->HeadSocketName
		: HeadSocketName;

	if (bEffectiveUseHeadSocketRotation && TargetMesh->DoesSocketExist(EffectiveHeadSocketName))
	{
		return TargetMesh->GetSocketTransform(EffectiveHeadSocketName, RTS_World);
	}

	return TargetMesh->GetComponentTransform();
}

void UShigureShaderCharacterComponent::RebuildRenderer()
{
	if (ShigureShader::IsOriginalComparisonActor(this))
	{
		SetComponentTickEnabled(false);
		DestroyOutlineMesh();
		DestroyFaceFeatureOverlayMesh();
		DynamicMaterials.Reset();
		return;
	}
	ResolveTargetMesh();
	ResolveKeyLight();
	if (IsValid(TargetMesh))
	{
		TargetMesh->SetCastShadow(true);
	}
	EnsureDynamicMaterials();
	EnsureOutlineMesh();
	EnsureFaceFeatureOverlayMesh();
	RefreshLighting();
}

void UShigureShaderCharacterComponent::RefreshLighting()
{
	if (ShigureShader::IsOriginalComparisonActor(this))
	{
		return;
	}
	ResolveTargetMesh();
	ResolveKeyLight();
	EnsureDynamicMaterials();

	if (!IsValid(TargetMesh))
	{
		return;
	}

	FVector LightDirection = DefaultLightDirectionWS.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	if (IsValid(KeyLight))
	{
		LightDirection = (-KeyLight->GetActorForwardVector()).GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	}

	const FTransform HeadTransform = GetHeadReferenceTransform();
	const FVector EffectiveHeadForwardLocal = IsValid(CharacterProfile)
		? CharacterProfile->HeadForwardLocal
		: HeadForwardLocal;
	const FVector EffectiveHeadRightLocal = IsValid(CharacterProfile)
		? CharacterProfile->HeadRightLocal
		: HeadRightLocal;
	const FVector EffectiveHeadUpLocal = IsValid(CharacterProfile)
		? CharacterProfile->HeadUpLocal
		: HeadUpLocal;
	const FName EffectiveHeadSocketName = IsValid(CharacterProfile)
		? CharacterProfile->HeadSocketName
		: HeadSocketName;
	const FVector HeadForward = HeadTransform.TransformVectorNoScale(EffectiveHeadForwardLocal).GetSafeNormal();
	const FVector HeadRight = HeadTransform.TransformVectorNoScale(EffectiveHeadRightLocal).GetSafeNormal();
	const FVector HeadUp = HeadTransform.TransformVectorNoScale(EffectiveHeadUpLocal).GetSafeNormal();
	UWorld* World = GetWorld();

	float TargetEnvironmentVisibility = 1.0f;
	if (bTraceEnvironmentVisibility && IsValid(KeyLight) && IsValid(World))
	{
		const FVector TraceOrigin = TargetMesh->DoesSocketExist(EffectiveHeadSocketName)
			? TargetMesh->GetSocketLocation(EffectiveHeadSocketName)
			: TargetMesh->Bounds.Origin;
		const float TraceRadius = FMath::Max(EnvironmentTraceRadius, 0.0f);
		const FVector TraceOffsets[] =
		{
			FVector::ZeroVector,
			HeadRight * TraceRadius,
			-HeadRight * TraceRadius,
			HeadUp * TraceRadius,
		};

		FCollisionQueryParams QueryParams;
		QueryParams.bTraceComplex = false;
		QueryParams.AddIgnoredActor(GetOwner());

		float VisibleSamples = 0.0f;
		for (const FVector& TraceOffset : TraceOffsets)
		{
			const FVector TraceStart = TraceOrigin + TraceOffset + LightDirection * 2.0f;
			const FVector TraceEnd = TraceStart + LightDirection * FMath::Max(EnvironmentTraceDistance, 100.0f);
			const bool bBlocked = World->LineTraceTestByChannel(
				TraceStart,
				TraceEnd,
				ECC_Visibility,
				QueryParams);
			VisibleSamples += bBlocked ? 0.0f : 1.0f;
		}
		TargetEnvironmentVisibility = VisibleSamples / UE_ARRAY_COUNT(TraceOffsets);
	}

	const float VisibilityDeltaTime = IsValid(World)
		? FMath::Clamp(World->GetDeltaSeconds(), 1.0f / 240.0f, 1.0f / 15.0f)
		: 1.0f / 60.0f;
	SmoothedEnvironmentVisibility = FMath::FInterpTo(
		SmoothedEnvironmentVisibility,
		TargetEnvironmentVisibility,
		VisibilityDeltaTime,
		FMath::Max(EnvironmentVisibilityInterpSpeed, 0.0f));

	for (UMaterialInstanceDynamic* DynamicMaterial : DynamicMaterials)
	{
		if (!IsValid(DynamicMaterial))
		{
			continue;
		}

		DynamicMaterial->SetVectorParameterValue(ShigureShader::LightDirectionParameter, FLinearColor(LightDirection.X, LightDirection.Y, LightDirection.Z, 0.0f));
		DynamicMaterial->SetVectorParameterValue(ShigureShader::HeadForwardParameter, FLinearColor(HeadForward.X, HeadForward.Y, HeadForward.Z, 0.0f));
		DynamicMaterial->SetVectorParameterValue(ShigureShader::HeadRightParameter, FLinearColor(HeadRight.X, HeadRight.Y, HeadRight.Z, 0.0f));
		DynamicMaterial->SetVectorParameterValue(ShigureShader::HeadUpParameter, FLinearColor(HeadUp.X, HeadUp.Y, HeadUp.Z, 0.0f));
		DynamicMaterial->SetScalarParameterValue(ShigureShader::WarmCoolParameter, WarmCoolBlend);
		DynamicMaterial->SetScalarParameterValue(
			ShigureShader::EnvironmentVisibilityParameter,
			SmoothedEnvironmentVisibility);
	}

	if (IsValid(OutlineMesh))
	{
		OutlineMesh->SetWorldTransform(TargetMesh->GetComponentTransform());
	}

	if (IsValid(FaceFeatureOverlayMesh))
	{
		FaceFeatureOverlayMesh->SetWorldTransform(TargetMesh->GetComponentTransform());
	}

	for (int32 Index = 0; Index < FaceFeatureOverlayDynamicMaterials.Num(); ++Index)
	{
		UMaterialInstanceDynamic* DynamicOverlay = FaceFeatureOverlayDynamicMaterials[Index];
		if (!IsValid(DynamicOverlay))
		{
			continue;
		}

		const UMaterialInterface* SourceMaterial = FaceFeatureOverlaySourceMaterials.IsValidIndex(Index)
			? FaceFeatureOverlaySourceMaterials[Index]
			: nullptr;
		const bool bIsFaceFeature = ShigureShader::ShouldRenderFaceFeatureOverlayForSlot(
			TargetMesh->GetSkeletalMeshAsset(), Index, SourceMaterial);
		DynamicOverlay->SetVectorParameterValue(
			ShigureShader::HeadForwardParameter,
			FLinearColor(HeadForward.X, HeadForward.Y, HeadForward.Z, 0.0f));
		DynamicOverlay->SetScalarParameterValue(
			ShigureShader::FaceFeatureOverlayOpacityParameter,
			bEnableFaceFeatureOverlay && bIsFaceFeature ? FaceFeatureOverlayOpacity : 0.0f);
	}

	for (UMaterialInstanceDynamic* DynamicOutline : OutlineDynamicMaterials)
	{
		if (IsValid(DynamicOutline))
		{
			DynamicOutline->SetScalarParameterValue(ShigureShader::OutlineWidthParameter, OutlineWidth);
			DynamicOutline->SetVectorParameterValue(ShigureShader::OutlineColorParameter, OutlineColor);
		}
	}
}
