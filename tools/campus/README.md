# 从模块化校园重新导入

普通网页开发和发布只需要 Node.js 24 和当前仓库。以下离线流程供维护本地 Blender 工程时使用。请先用 `npm ci` 安装依赖。

默认把三个目录放在同一层级。

- `ubc-blender/UBC_Campus/Blender/Modular/Campus.blend` 及其链接库包含现役校园。导出器在后台读求值后的网格和物体材质槽，不保存场景。
- `ubc-threejs/` 是本仓库。保留已发布的扫描材质、天空全景、植被模型库、UE5 红橡树包及其叶片散布。树木清单和种植变换重新读取 Blender 数据。
- `ubc-web-source/UBC_Campus/Scripts/Export_Boxwood.py` 及其 RoseGarden 依赖提供精细黄杨。离线源文件和创作软件无须部署。烘焙环境使用 `ubc-web-source/.venv` 中的 Python 3.12，可用 pip 安装 `numpy scipy Pillow shapely>=2.1 embreex`。

在网站根目录用 PowerShell 7 运行。可以用 `-Campus`、`-Source`、`-Blender` 和 `-Python` 指定路径。

```powershell
./tools/campus/Import-Campus.ps1
./tools/campus/Install-Campus.ps1
npm run build
node tools/menu-previews.mjs
npm run build
npm test
npm run test:menu
npm run test:display
npm run test:ios
```

导入先在 `test-results/modular` 生成原始数据、日间和 20:15 两套四反弹光照及分包。光照复核命令为 `python tools/campus/bake_light.py --verify`。打包时逐字节检查地面、植被、建筑和光照。安装前会保留上一次的中间目录。安装时会把原有网页资源移到 `test-results/before-时间戳`，仅切换本次重建的目录和索引。

建筑玻璃使用分组透明混合。花坛近景用实例模型，远景用原网格的多方向投影。细草由网页按距离生成，远区部分草本使用固定种子抽样。玻璃投影辅助面、路缘和农场的部分程序化细节未展开。普通树使用简化遮挡体烘焙，Main Mall 红橡单独进行树叶透射采样。
