# 从模块化校园重新导入

普通网页开发和发布只需要 Node.js 24 和当前仓库。以下离线流程供维护本地 Blender 工程时使用。请先用 `npm ci` 安装依赖。

默认把三个目录放在同一层级。

- `ubc-blender/UBC_Campus/Blender/Modular/Campus.blend` 及其链接库包含现役校园。导出器在后台读求值后的网格和物体材质槽，不保存场景。
- `ubc-blender/UBC_Campus/Blender/Modules/BeatyInterior.blend` 是校园主场景链接的博物馆内景。重新导出时 `export_beaty.py` 按单独的资源包处理它，`export_props.py` 跳过这些物件。与内景一起保留已开洞的 BETY 外壳与 SEC_005_011 地形，防止旧幕墙和草坪遮挡展柜。
- `ubc-threejs/` 是本仓库。保留已发布的扫描材质、天空全景、植被模型库、UE5 红橡树包及其叶片散布。树木清单和种植变换重新读取 Blender 数据。
- `ubc-web-source/UBC_Campus/Scripts/Export_Boxwood.py` 及其 RoseGarden 依赖提供精细黄杨。离线源文件和创作软件无须部署。烘焙环境使用 `ubc-web-source/.venv` 中的 Python 3.12，可用 pip 安装 `numpy scipy Pillow shapely>=2.1 embreex`。

网页地形使用 `pack-lawn-edge.mjs` 从原始分块里识别铺装收边和草地，输出 `ground/cells/lawn-edge.bin`。改变地形后应和分块同步打包。铺砖磨损贴图 `public/ground/PaverWear.png` 保留在仓库中，需要重建时运行 `python -B tools/campus/paver_wear.py`，再同步到 Blender。红、绿、蓝三个通道分别控制边缘缺损、沉积物和裂纹。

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

导入先在 `test-results/modular` 生成原始数据、日间、20:15 和 22:30 三套四反弹光照及分包。`lamps.py` 从街具网格中提取灯位，`lamp_depth.py` 预计算每盏灯向下半球的 128 × 128 遮挡深度。更换灯具、建筑或植被后需重新导出并更新相应数据。光照复核命令为 `python tools/campus/bake_light.py --verify`。打包时逐字节检查地面、植被、建筑和无损光照数据。安装前会保留上一次的中间目录。安装时会把原有网页资源移到 `test-results/before-时间戳`，仅切换本次重建的目录和索引。

运行 `pack-props.mjs` 后，`unit_paving.py` 按 `unit-paving.json` 的 Blender 物体与材质名筛选向上的铺装面，再按量化位置和拆分法线匹配最终分块。`props/paving.bin` 保存各块顶点数及一组跳过长度、选中长度。跨材质共用的边界不会被部分标记。

## 混合光照

网页版只使用混合光照。日间、傍晚和夜间各自加载间接光，太阳阴影和灯光由浏览器实时计算。重新导入时保留 `public/finishes` 下的 `sun.bin`、`gold.bin` 及同名 JSON 天空全景索引。夜空由 `src/night-sky.js` 生成。

- 全校间接光探针的水平间距为 1.7 × 1.9 米。Main Mall 的 16 厘米地面层每像素使用 48 条光线。打包时将平方根编码后的通道值取到最近的 3 的倍数，最大误差为一个色阶。
- `python -B tools/campus/ground_detail.py` 在同一范围生成 5 厘米近景光照，每时段有效区域为 6,144 × 28,640 像素。每像素追踪 6 条光线，每个 3 × 3 邻域交错采集 54 个方向，使用四次漫反射和空间滤波。加 `--verify` 校验两个像素的相邻边界和三个时段的天空遮挡。
- `python -B tools/campus/pack_ground_detail.py` 输出 8 × 32 组 WebP 分块到 `test-results/ground-5/packed`。每组包括三套 RGB 辐照度和一套共享天空遮挡。网页只请求当前时段和遮挡，解码后将四个小页写入已有纹理数组。
- `bake_receivers.py` 从图书馆花园的台阶和座板原网格取四角，每个采样点追踪 128 条光线，输出共享天空和三个时段的无损包。图集边缘向外复制一个像素。如果改动了这些模型，请复核分块、朝向与角点，用新生成的 `test-results/modular/stage/public/finishes/receivers/index.json` 更新 `src/receivers.json`，再装配。独立复测已发布数据可运行 `python -B tools/campus/measure_receivers.py`。
- `assemble.mjs` 收集 `finishes/field` 的三个时段、`finishes/ground-detail` 的辐照度和天空遮挡、路灯位置与 `lamp-depth.bin` 遮挡深度。安装后运行 `npm run build` 和 `node tools/verify-site.mjs` 检查网站资源。

原全烘焙工具 `tools/campus/sun_atlas.py`、`tools/bake-sky.mjs` 和 `tools/campus/bake_lamps.py` 仅保留在 Git 源码中，供离线实验。导入流程不再运行这些工具，网站不再部署其太阳可见性图、预积分天空或固定灯光图。

[玻璃清单](../../src/open-glazing.json)按楼栋、材质色和近远景三角面区间指定需要透光的玻璃。区间从零开始，结束编号不包含在内。8 栋楼内的背板与玻璃颜色相同，变更 Blender 拓扑或导出顺序后需重新对照这几栋的原始材质槽。街具层在 `pack_props.py` 根据原始材质名设置 `0x81`，保留碰撞并从遮挡烘焙中排除。运行 `node tools/verify-glazing.mjs public` 可核对透明面、丝印层和 IKB 露台。

夜间窗光使用 [窗户材质表](../../src/window-finishes.json) 识别槽玻璃并排除复用玻璃颜色的五金等部件。窗后平均线性出射辐亮度采用RGB (0.09, 0.063, 0.036)。`transport.py` 将命中窗户的发光贡献叠加到夜间路径，并考虑入射角与天窗朝向。透明护栏不作为发光墙面。夜间三层烘焙共用 `gi.nightRange` 控制的编码范围，必须和分块索引一同发布。

建筑玻璃使用分组透明混合。花坛近景用实例模型，远景用原网格的多方向投影。细草由网页按距离生成，远区部分草本使用固定种子抽样。玻璃投影辅助面、路缘和农场的部分程序化细节未展开。普通树使用简化遮挡体烘焙，Main Mall 红橡单独进行树叶透射采样。
