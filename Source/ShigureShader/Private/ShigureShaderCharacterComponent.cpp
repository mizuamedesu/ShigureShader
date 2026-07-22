#include "ShigureShaderCharacterComponent.h"

#include "Components/SkeletalMeshComponent.h"
#include "Components/LightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace ShigureShader
{
	static const FName OutlineComponentTag(TEXT("ShigureShaderOutline"));
	static const FName LightDirectionParameter(TEXT("NPR_LightDirectionWS"));
	static const FName HeadForwardParameter(TEXT("NPR_HeadForwardWS"));
	static const FName HeadRightParameter(TEXT("NPR_HeadRightWS"));
	static const FName HeadUpParameter(TEXT("NPR_HeadUpWS"));
	static const FName WarmCoolParameter(TEXT("NPR_WarmCoolBlend"));
	static const FName OutlineWidthParameter(TEXT("NPR_OutlineWidth"));
	static const FName OutlineColorParameter(TEXT("NPR_OutlineColor"));
	static const FName OutlineEnabledParameter(TEXT("NPR_OutlineEnabled"));

	static bool IsOutlineComponent(const USkeletalMeshComponent* Component)
	{
		return IsValid(Component)
			&& (Component->ComponentHasTag(OutlineComponentTag)
				|| Component->GetName().Contains(TEXT("Outline")));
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
}

void UShigureShaderCharacterComponent::OnRegister()
{
	Super::OnRegister();
	RebuildRenderer();
}

void UShigureShaderCharacterComponent::OnUnregister()
{
	DynamicMaterials.Reset();
	OutlineDynamicMaterials.Reset();
	OutlineMesh = nullptr;
	Super::OnUnregister();
}

void UShigureShaderCharacterComponent::BeginPlay()
{
	Super::BeginPlay();
	RebuildRenderer();
}

void UShigureShaderCharacterComponent::TickComponent(
	float DeltaTime,
	ELevelTick TickType,
	FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	RefreshLighting();
}

void UShigureShaderCharacterComponent::ResolveTargetMesh()
{
	if (IsValid(TargetMesh) && !ShigureShader::IsOutlineComponent(TargetMesh))
	{
		return;
	}

	TargetMesh = nullptr;
	if (AActor* Owner = GetOwner())
	{
		TInlineComponentArray<USkeletalMeshComponent*> MeshComponents(Owner);
		for (USkeletalMeshComponent* Candidate : MeshComponents)
		{
			if (IsValid(Candidate) && !ShigureShader::IsOutlineComponent(Candidate))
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
	if (IsValid(OutlineMesh))
	{
		OutlineMesh->DestroyComponent();
	}
	OutlineMesh = nullptr;
}

FTransform UShigureShaderCharacterComponent::GetHeadReferenceTransform() const
{
	if (!IsValid(TargetMesh))
	{
		return FTransform::Identity;
	}

	if (bUseHeadSocketRotation && TargetMesh->DoesSocketExist(HeadSocketName))
	{
		return TargetMesh->GetSocketTransform(HeadSocketName, RTS_World);
	}

	return TargetMesh->GetComponentTransform();
}

void UShigureShaderCharacterComponent::RebuildRenderer()
{
	ResolveTargetMesh();
	ResolveKeyLight();
	if (IsValid(TargetMesh))
	{
		TargetMesh->SetCastShadow(true);
	}
	EnsureDynamicMaterials();
	EnsureOutlineMesh();
	RefreshLighting();
}

void UShigureShaderCharacterComponent::RefreshLighting()
{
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
	const FVector HeadForward = HeadTransform.TransformVectorNoScale(HeadForwardLocal).GetSafeNormal();
	const FVector HeadRight = HeadTransform.TransformVectorNoScale(HeadRightLocal).GetSafeNormal();
	const FVector HeadUp = HeadTransform.TransformVectorNoScale(HeadUpLocal).GetSafeNormal();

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
	}

	if (IsValid(OutlineMesh))
	{
		OutlineMesh->SetWorldTransform(TargetMesh->GetComponentTransform());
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
