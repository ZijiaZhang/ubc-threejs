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

## 独立的 5 厘米表面光照

`Run-Atlas.ps1` 在本机运行，使用与上文相同的 Python 及支持 C++14 的 g++ 或 clang++。输入是当前网页的完整网格和同版 `test-results/modular/raw` 烘焙场景。需要先完成常规导出。第二个仓库是网页目录旁的 `ubc-lightmaps`，远端为 [ZijiaZhang/ubc-lightmaps](https://github.com/ZijiaZhang/ubc-lightmaps)。单独运行 `./tools/campus/Run-Atlas.ps1` 只做本地烘焙。使用 `-Publish` 才会分批上传。发布器只接收已写入 `done.json` 的完整网格，校验后每批最多上传 100 MiB，给 Git 历史预留空间，将工作树预算设为 9.5 GB。

- `atlas_meshes.py` 读取网页全精度网格。静态表面按原始顶点和三角形编号建立 UV，跳过水面、植被和零面积三角形。遮挡物包含全校建筑、Beaty 内装、各层街具、Main Mall 红橡和其余树木的简化树冠。
- `atlas_charts.py` 按相邻边和朝向分离表面，检查投影重叠。`atlas_layout.py` 为每个网格分配 16 列的虚拟图集，四分之一纹素量化 UV。每页有效范围 640 × 640，四边各留 1 像素供双线性过滤。大面跨页共享边界，小面单独留边。图集页可以装下多个位置和朝向的表面。
- `atlas_raster.py` 反算三角形上的位置和法线。`atlas_trace.py` 每点发射 6 条半球光线，三个时段共享路径，最多 4 次漫反射。只在同一展开面内滤波并向空白边缘扩色。漫反射辐照度采用平方根编码，夜间单独扩展动态范围。
- `atlas_bake.py` 每页写出 3 张不带透明通道的 WebP Q84 辐照度图和一张共享的 WebP Q88 天空遮挡图。二进制分片按编号拼接，图片直接解码，UV 和清单用 gzip 解码。分片上限 384 KiB，清单单独请求。WebGL 手机同时保留 4 个精细页面，其他设备保留 32 个，近处无可用页时使用原有照明。
- 本地查看 `test-results/atlas/progress.json`、`bake.log`、`bake.err` 和 `publication.jsonl`。创建 `test-results/atlas/STOP` 可在页边界暂停，恢复时移走这个标记，重新运行同一命令。若更换了模型、UV 编码或烘焙参数，应使用新的版本目录和独立工作目录，保持已发布地址的内容不变。
- `python -B tools/campus/publish_lightmaps.py --dry-run` 只做发布预检。去掉参数会将一批有效单元发布到光照仓库。网页每次开始漫步时重新验证索引，按位置下载当前时段与天空，不需要随每一批数据重新构建网页。
- 第二版（`v2`）把每个网格的光照页合并成最大 1 MiB 的分包。`bake_campus.py` 从冻结的场景烘焙并调用 `stage_atlas.py`，在工作目录的 `bundled/` 生成待发布文件，在 `mobile/` 生成 iOS 索引。`python -B tools/campus/publish_bundles.py test-results/atlas-campus12/bundled/v2` 分批推送到光照仓库，最后才提交索引，中断后重新运行即可续传。加 `--dry-run` 只做检查，并报告光照仓库的大小和余量。
- 第三版（`v3`）的格式与 `v2` 相同，纹素为 15 厘米，按当前的街具和地面网格烘焙，所以网页读取它时不用 `props/thinned.bin` 的掩码，也不用分块里另存的 UV 名称。暂存命令为 `python -B tools/campus/stage_atlas.py <工作目录> --version 3 --public <烘焙所用的 public>`，发布时把 `bundled/v3` 交给 `publish_bundles.py`。以后再改动分块的顶点时，需要为 `v3` 另写一份掩码。
- `src/light-version.js` 决定网页使用哪一版，默认取 `src/ios-atlas-cells.js` 中的版本号。地址里加 `?light-version=2` 或 `?light-version=3` 可在电脑上对比两版。确认 `v3` 没有黑色地面后，把同一文件里的 `hideCovered` 改为 `false`，关掉为 `v2` 准备的遮盖。
- 光照仓库推送完成后，再把 `bundled/BonesLight.bin` 复制到 `public/beaty/`，用 `mobile/` 下的 `public/finishes/ios-atlas/` 和 `src/ios-atlas-cells.js` 替换网页中的同名内容，并从 `test-results/campus-aux12/finishes` 更新 `public/finishes`。网页按 `src/ios-atlas-cells.js` 中的版本号选择光照版本。
- 最后运行 `python -B tools/campus/atlas_views.py ../ubc-lightmaps/v3`，约八分钟。它从每个 4 米方格的站立高度发射光线，记下能看到的光照页和距离，写入 `public/finishes/atlas-views/`，供手机在 WebGPU 下挑选页面。围栏院子和博物馆地下展厅上方的庭院也有名单。它读取 `node tools/bake-covered.mjs` 留在 `test-results/covered` 的可站位置，两者都要用同一批网格。加 `--pack` 只重新打包。
- `node tools/atlas-test.mjs` 使用已经构建的网页和线上光照仓库进行浏览器集成测试。设置 `ENGINE=webkit` 使用移动端视口，设置 `URL` 可测试线上网页。替换光照源时在构建前设置 `VITE_ATLAS_ROOT`，指向含 `index.bin` 的目录。

## 楼下的可行走空间

`places.json` 的测绘轮廓常沿屋顶或上层外墙走。`node tools/bake-covered.mjs` 用网页的地面、街具和建筑网格，从开阔地面出发按 `walk.js` 的步高搜索轮廓后能站人的位置，写入 `public/ground/covered.bin`。轮廓外的栏杆、楼梯侧墙、柱子和矮墙写入 `public/ground/barriers.bin`，它们围住的地面也一并记录，从地图落在里面的访客可以走出来。横跨测绘步道、附近又没有绕行路线的栏杆会留出缺口。更换建筑、街具、地形或轮廓后需重新运行，约六分钟。留意新增的大面积区域，空壳建筑的缝隙会让搜索进入室内。这类区域写进脚本开头的 `indoors`，门洞写进 `plugs`。完成后运行 `npm run test:walk`。

## 楼内首层的光照

`export_rooms.py` 把 `GroundRooms.py` 搭好的首层导出到 `public/rooms/<楼号>/`，并烘焙日间、傍晚、夜间和室内灯具的光照。第一步在 Blender 中读取模型，第二步在 `--python` 指定的环境中计算。周围的街道和建筑取自 `test-results/gpu-bake/scene`，玻璃和访客可站的位置取自 `Build/Post/GroundShell/<楼号>/`。

```powershell
blender -b --factory-startup GroundESB.blend --python-exit-code 1 -P tools/campus/export_rooms.py -- --code ESB --python ../ubc-web-source/.venv/Scripts/python.exe --out test-results/try/rooms/esb
python -B tools/campus/room_view.py test-results/try/rooms/esb look.png "-4.4 -80.7 82 0.03" --light sun,lamps --clay
```

- 平整的墙、地面、天花板和桌面使用光照页，弯曲和细小的物件仍按顶点存储光照。`room_light.py` 先从访客能站的位置和楼外街道判断哪些面看得见，再把 0.25 平方米以上的平面展开成矩形。台面 0.1 平方米起。离访客 6 米以内的纹素为台面 2.5 厘米、地面 4 厘米、墙面 5 厘米、天花板 8 厘米，更远处为 15 至 25 厘米。每栋楼最多 18 页，超出时整体放大纹素。看不见的面不占页面，也不细分。
- `room_trace.py` 用 NVIDIA Warp 在显卡上追踪。光照估计和太阳、天空的数值与 `transport.py` 一致。先用少量光线算出每个面反射出的光，再从每个纹素发出 1024 条光线读取这些结果，所以比室外的估计多一次反弹。降噪只在同一张展开面内进行，离家具越近，滤波范围越小。日光最后再平滑两遍，不找边缘，否则大片柔和的影子边上会留下碎块。本机没有 Warp 时自动改用 Embree，追踪慢两百倍左右，只适合配合 `--samples 4` 之类的小数值试算。加 `--cpu` 可以强制使用。
- 灯光从灯具发光面（材质 `Lamp`）的三角形上取样。`data.json` 中的灯位与下方 0.6 米内的发光面配对，没有配对的灯位把光通量分给 3 米内朝下的空闲发光面，仍找不到时当作小球。发光面要朝下建：朝上的把光照进灯罩或天花板，房间就暗，导出日志会用 `TURN … LENSES OVER` 列出这样的灯。小型筒灯的光束较窄，灯管和灯盘向整个半球发光。访客可站地面上灯光的第 80 百分位固定为同一亮度，因此调整瓦数只改变明暗分布。屋顶没有真正打开的天窗也是一块 `Lamp`，颜色写成 `Tone(颜色, 'gloss')` 后，网页让它显示天空：白天亮，傍晚偏暖，夜里近乎全黑。烘焙仍把它当作灯，夜里它下方的地面还会有一点光。
- `Light*.bin` 是 WebP 容器，每页两张图。第一张是平方根编码的光照，每张展开面有自己的增益。第二张的绿色是天空可见比例，灯光页中是反射用的接触遮挡，不足 8% 的天空光逐渐并入第一张，避免暗处出现色块，红色和蓝色是光线偏向，供法线贴图使用。名称带 `S` 的是手机使用的半尺寸版本，不含偏向。光照页由 `ffmpeg` 以 `icon` 预设编码，它关闭 WebP 的块边平滑，否则亮面的颜色会渗进相邻的暗面，在灰墙上留下绿边。文件大小几乎不变。没有 `ffmpeg` 时退回 Pillow，并打印提示。
- `FabricSun.bin`、`ContentsGold.bin` 等是其余物件顶点上的光照，每个时段一个文件，每个顶点四字节：四次方根编码的光照和平方根编码的天空可见比例。灯光与时段无关，存在网格文件里。文件头带有对应网格的摘要，`node tools/rooms-walk-test.mjs <文件夹>` 会核对。
- 使用 RTX 4090、每个纹素 1024 条光线时，ESB 约 9 分钟，占用显存 2.9 GB，成品 6.1 MB。ALUM 为 3 至 5 分钟、4.7 MB，MOA 为 5 至 10 分钟、5.2 MB。显卡同时有其他任务时会更慢。
- 加 `--pages` 只重做已有目录中的光照页，加 `--shade` 只重做手机的阴影模型。改动模型后需要完整运行。`--samples 64` 可以在几分钟内得到粗略结果。
- `room_view.py` 读取成品并从给定位置画出只有烘焙光照的画面，不需要浏览器。参数依次为 u、v、朝向、俯仰和可选的楼层高度。`--clay` 把所有表面换成同一种灰色，`--small` 使用手机的页面，`--page 3` 直接输出某一页。发布前先检查灯下的光斑、桌椅的影子和窗边的明暗过渡。
- 首次处理一栋楼时，周围 170 米的网格缓存在 `test-results/rooms/near-*.npz`，每个 50 到 840 MB。旁边的 `seen-*.npz` 记录访客看得见哪些面，`--pages` 靠它得到与上次相同的展开面。模型或地形变化后会生成新文件，旧文件可以删除。
- 烘焙场景 `test-results/gpu-bake/scene` 早于 2025 年高程的地面，所以 `export_rooms.py` 按 `open_ground.py` 里 `SCENE` 所指版本的图块找出要移走的地面。重做全校烘焙场景后，把 `SCENE` 改成那个场景所用的提交。
- 网页用同一份光照画每个面的正反两面。访客主要从背面看到的面在导出时翻转，否则它们在网页里是黑的。四周全被挡住的小物件借用一米内朝向相同的顶点的光照。`room_light.py` 的 `LANES` 列出补画的旧外墙，它们在几乎没有光的窄道里，和旁边沿用全校光照的墙相接，天空光取一个下限。
- 白天和傍晚的光照图质量不低于 94，否则白墙上会看出粉绿色的压缩块。夜间看不出差别，质量较低。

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
