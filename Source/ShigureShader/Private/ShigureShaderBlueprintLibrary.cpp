#include "ShigureShaderBlueprintLibrary.h"

#include "ShigureShaderCharacterComponent.h"
#include "GameFramework/Actor.h"

UShigureShaderCharacterComponent* UShigureShaderBlueprintLibrary::AddRendererComponent(AActor* Actor)
{
	if (!IsValid(Actor))
	{
		return nullptr;
	}

	if (UShigureShaderCharacterComponent* Existing = Actor->FindComponentByClass<UShigureShaderCharacterComponent>())
	{
		Existing->RebuildRenderer();
		return Existing;
	}

	Actor->Modify();
	UShigureShaderCharacterComponent* Component = NewObject<UShigureShaderCharacterComponent>(
		Actor,
		UShigureShaderCharacterComponent::StaticClass(),
		TEXT("ShigureShaderCharacter"),
		RF_Transactional);
	Component->CreationMethod = EComponentCreationMethod::Instance;
	Actor->AddInstanceComponent(Component);
	Component->RegisterComponent();
	Component->RebuildRenderer();
	return Component;
}
