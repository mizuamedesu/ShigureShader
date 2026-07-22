# ShigureShader

UE 5.5向けのキャラクターNPRプラグインです。Unreal Engine本体やVRM4Uの
ソースコードは変更しません。

## レンダリング構成

- Body / Skin: 暖色・寒色の2本のライティングランプ、広く柔らかいマット影、AO、抑制したスペキュラ、リム
- Face: 頭部座標で左右反転するFace SDF方式（SDF未指定時は解析的な代替陰影）
- Hair: 接線方向の二重異方性ハイライト
- Eye: 低コントラスト陰影と小さな角膜ハイライト
- Outline: Leader Poseで追従する第2スキンメッシュの反転ハル
- Runtime: Directional Lightと頭部軸をDynamic Material Instanceへ同期

シェーダーの主要部分はマテリアル内のカスタムHLSLで評価し、Default Litの標準シャドウと
組み合わせます。独自Deferred Shading ModelやEngine forkは不要です。

## 導入

1. `ShigureShader` フォルダを対象プロジェクトの `Plugins` にコピーします。
2. プロジェクトを開き、Shigure Shaderを有効にします。
3. キャラクターActorへ `Shigure Shader Character` コンポーネントを追加します。
4. Skeletal Meshの各スロットへ、用途に合う `/ShigureShader/Materials/M_NPR_*` の
   Material Instanceを割り当てます。

コンポーネントはActor上のSkeletal Meshを自動検出します。`Key Light`が未指定なら、
シーン内で最も強いDirectional Lightを使用します。

## このサンプルVRMを再生成

次のスクリプトを `UnrealEditor-Cmd -ExecutePythonScript=` で実行します。

`Content/Python/build_shigure_shader.py`

実行時はプロジェクト内のSkeletal Meshパスを環境変数で指定します。

`SHIGURE_SOURCE_MESH_ASSET=/Game/Characters/SK_YourCharacter`

生成先は次の2箇所です。

- プラグイン共通アセット: `/ShigureShader/Materials`, `/ShigureShader/Textures`
- キャラクター固有アセット: `/Game/ShigureShaderPreview`

元のVRM/Skeletal Meshは変更しません。モデルデータはプラグインや配布ZIPへ含めません。

## テクスチャ規約

- `NPR_ControlMap.R`: スペキュラマスク
- `NPR_ControlMap.G`: AO
- `NPR_MatteShadowStrength`: 影側の拡散密度とスペキュラ抑制量
- `NPR_ShadowReceiveStrength`: Unreal標準の実シャドウを受ける割合
- `NPR_WarmRamp` / `NPR_CoolRamp`: 横方向が明暗、縦方向が材質行
- `NPR_FaceSDF.A`: 顔の陰影境界。使用時は `NPR_UseFaceSDF = 1`

顔SDFはキャラクターごとにUVと正面軸を確認してください。必要ならコンポーネントの
`Head Forward Local`, `Head Right Local`, `Head Up Local`を調整し、頭ボーンに安定して
追従させる場合は`Use Head Socket Rotation`を有効にします。

Body / Skin / Face / Hair / EyeはDefault Litの実シャドウを受けます。一方でライティング
法線をキーライト方向へ固定し、通常の丸い3D陰影を抑えています。Sky Light、Virtual
Shadow Map、Contact Shadowの結果は`NPR_ShadowReceiveStrength`でNPRフィルと混合します。
Body / Hairの方向ランプ、Face SDF影、方向スペキュラは初期値0です。必要な場合だけ
Material Instance側で明示的に有効化します。

サンプルの実シャドウ混合率はBody 0.68、Skin 0.60、Face 0.56、Hair 0.66、Eye 0.48です。

## 主なファイル

- `Shaders/Private/ShigureShaderCharacter.ush`: 部位別HLSL
- `Source/ShigureShader`: ランタイムのライト同期と輪郭メッシュ
- `Source/ShigureShaderEditor`: UE 5.5 Pythonで非公開のWPO接続だけを補助
- `Content/Python/build_shigure_shader.py`: マスター材・MI・複製VRMの自動生成
