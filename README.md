# ShigureShader

UE 5.5〜5.8向けのキャラクターNPRプラグインです。macOSに加えてWindows
（Win64）でも利用できます。Unreal Engine本体やVRM4Uのソースコードは変更しません。

## 対応環境

- Unreal Engine 5.5〜5.8
- Windows Win64 / macOS
- UE 5.8.1 Win64ではEditor・Development・Shippingの各ターゲットをビルド確認済み

GitHubから取得する版はソースプラグインです。Windowsで初回起動時にビルドを求められる場合は、
Visual Studio 2022の「C++によるゲーム開発」を導入するか、次のコマンドで配布用プラグインを
事前ビルドできます。

```powershell
pwsh -File .\Scripts\BuildPlugin-Win64.ps1 `
  -EngineRoot C:\UnrealEngine\UE5.8 `
  -OutputDir C:\Temp\ShigureShader-UE5.8-Win64
```

出力先は既存ファイルを上書きしない空のフォルダを指定してください。

## レンダリング構成

- Body / Skin: 暖色・寒色の2本のライティングランプ、広く柔らかいマット影、AO、抑制したスペキュラ、リム
- Face: 頭部座標で左右反転するFace SDF方式（SDF未指定時は解析的な代替陰影）
- Face: 頬・鼻・顎に頂点法線由来の球体的な明暗を入れず、頭部座標のSDFを使用
- Face Shadow: 顔・目・眉・口・前髪セクションの自己投影を切り、顔の局所的な3D影を作らない
- Hair: 接線方向の二重異方性ハイライト
- Eye: 低コントラスト陰影と小さな角膜ハイライト
- Face Overlay: 目・虹彩・ハイライト・アイライン・眉だけを前髪越しに薄く表示（口・肌は対象外）
- Outline: Leader Poseで追従する第2スキンメッシュの反転ハル
- Runtime: Directional Light、頭部軸、頭部からキーライトへの環境遮蔽をDynamic Material Instanceへ同期

シェーダーの主要部分はマテリアル内のカスタムHLSLで評価し、Default Litの標準シャドウと
組み合わせます。独自Deferred Shading ModelやEngine forkは不要です。

## 導入

1. `ShigureShader` フォルダを対象プロジェクトの `Plugins` にコピーします。
2. プロジェクトを開き、Shigure Shaderを有効にします。
3. キャラクターActorへ `Shigure Shader Character` コンポーネントを追加します。
4. Skeletal Meshの各スロットへ、用途に合う `/ShigureShader/Materials/M_NPR_*` の
   Material Instanceを割り当てます。

コンポーネントはActor上のSkeletal Meshを自動検出します。`Key Light`が未指定なら、
シーン内で最も強いDirectional Lightを使用します。自動生成を使う場合は、生成された
Character Profileをコンポーネントへ設定することでキャラクター固有のスロット対応と頭部軸も
同時に使用できます。

## このサンプルVRMを再生成

次のスクリプトを `UnrealEditor-Cmd -ExecutePythonScript=` で実行します。

`Content/Python/build_shigure_shader.py`

実行時はプロジェクト内のSkeletal Meshパスを環境変数で指定します。

`SHIGURE_SOURCE_MESH_ASSET=/Game/Characters/SK_YourCharacter`

生成先は次の2箇所です。

- プラグイン共通アセット: `/ShigureShader/Materials`, `/ShigureShader/Textures`
- キャラクター固有アセット: `/Game/ShigureShaderGenerated/<Skeletal Mesh名>`
- 永続Character Profile: `/Game/ShigureShaderProfiles/P_<Skeletal Mesh名>_ShigureProfile`

モデルごとに生成先を分離するため、別のVRMを処理しても既存キャラクターのMaterial
Instanceやテクスチャ参照は上書きされません。元のVRM/Skeletal Meshは変更しません。
モデルデータはプラグインや配布ZIPへ含めません。

## Character Profile

初回生成時にSkeletal Meshの全マテリアルスロットからCharacter Profileを作成します。
2回目以降は既存Profileを読み込み、手動調整したルールを維持します。生成MIを作り直しても
Profileと複製Skeletal Meshのパッケージは削除しないため、配置済みActorの参照も維持されます。

各`Material Rule`は次を保持します。

- `Slot Name`: 完全一致するSkeletal Meshスロット名。最優先の識別子
- `Material Name`: スロット名が変わった場合の元マテリアル名フォールバック
- `Role`: Body / Skin / Face / Hair / Eye。使用するマスター材を明示
- `Disable Shadow Casting`: そのセクションだけ自己投影を切り、外部影の受光は維持

`Automatic Material Fallback`を有効にしたスロットだけ、名前による自動判定を使用します。
つまり`hair`や`skin`などの命名規則は初期Profile作成と未設定スロットのフォールバックに限定され、
通常の再生成結果は完全一致のProfileルールで決まります。命名規則が異なるVRMでも、Profileの
`Role`を直せばEngineコードやHLSLを変更せず適用できます。

Profileには`Head Socket Name`、`Use Head Socket Rotation`、`Head Forward/Right/Up Local`
も保存します。正面軸やボーン構成が異なるキャラクターはここだけを調整できます。

既存の別Profileを明示する場合は次を指定します。

`SHIGURE_CHARACTER_PROFILE=/Game/Characters/P_MyCharacter_ShigureProfile`

配置済みActorも生成メッシュへ置き換える場合だけ、次を追加します。

`SHIGURE_UPDATE_PLACED_ACTORS=1`

デフォルトではレベルを変更しません。プラグイン共通のマスター材を再生成する必要がある
場合だけ `SHIGURE_REBUILD_PLUGIN_ASSETS=1` を指定します。
VRM4Uデフォルト材との比較用Actorには`ShigureOriginal`タグを付けると、配置更新の対象外になります。

## テクスチャ規約

- `NPR_ControlMap.R`: スペキュラマスク
- `NPR_ControlMap.G`: AO
- `NPR_MatteShadowStrength`: 影側の拡散密度とスペキュラ抑制量
- `NPR_ShadowReceiveStrength`: Unreal標準の実シャドウを受ける割合
- `NPR_AmbientFillStrength`: 実シャドウ内に残す非ライティング色の量
- `NPR_ColorDensity`: 元テクスチャの中間色を締めて白浮きを抑える量
- `NPR_WarmRamp` / `NPR_CoolRamp`: 横方向が明暗、縦方向が材質行
- `NPR_FaceSDF.A`: 顔の陰影境界。使用時は `NPR_UseFaceSDF = 1`

顔SDFはキャラクターごとにUVと正面軸を確認してください。必要ならコンポーネントの
`Head Forward Local`, `Head Right Local`, `Head Up Local`を調整し、頭ボーンに安定して
追従させる場合は`Use Head Socket Rotation`を有効にします。

Body / Skin / Face / Hair / EyeはDefault Litの実シャドウを受けます。一方でライティング
法線をキーライト方向へ固定し、通常の丸い3D陰影を抑えています。Sky Light、Virtual
Shadow Map、Contact Shadowの結果は`NPR_ShadowReceiveStrength`でNPRフィルと混合します。
顔はDefault Lit側を主成分にして実際のシーン影を受けます。生成メッシュでは顔・目・眉・口・
前髪セクションを影のキャスターから外し、鼻や顔パーツが顔面へ落とす局所的な自己投影を防ぎます。
額に線状の疑似影も追加しません。顔は外部オブジェクトの影を引き続き受け、HairBackとBodyの
実シャドウも維持します。
頭部からキーライトへ4本の遮蔽トレースを行い、日陰では顔全体の方向ライトを抑えます。
顔の向きだけで日向扱いにはならず、アンビエントフィルによる白浮きも抑えます。
Body / Hairの方向ランプ、Face SDF影、方向スペキュラは初期値0です。必要な場合だけ
Material Instance側で明示的に有効化します。

`Shigure Shader Character`の`Face Feature Overlay`はデフォルトで有効です。前髪越しの
濃さは`Face Feature Overlay Opacity`で調整できます。通常の目には重ねず、顔のすぐ手前にある
前髪で隠れた箇所だけを深度差から検出します。正面から側面に移ると自動で消えるため、目や眉が
後頭部・壁・遠いオブジェクト越しに表示されることはありません。

サンプルの実シャドウ混合率はBody 0.68、Skin 0.60、Face 0.50、Hair 0.66、Eye 0.48です。
Faceは`NPR_AmbientFillStrength = 0.36`を使用します。
`NPR_FaceShadowColor`は暖色の重なりで肌が茶色くならないよう、低彩度の寒色影を使用します。

## 主なファイル

- `Shaders/Private/ShigureShaderCharacter.ush`: 部位別HLSL
- `Source/ShigureShader`: Character Profile、ランタイムのライト同期と輪郭メッシュ
- `Source/ShigureShaderEditor`: UE 5.5〜5.8のPythonで非公開のWPO接続だけを補助
- `Content/Python/build_shigure_shader.py`: Profile・マスター材・MI・複製VRMの自動生成
