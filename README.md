# UBC Vancouver 校园漫步

[进入校园](https://zijiazhang.github.io/ubc-threejs/) · [图书馆花园平台](https://zijiazhang.github.io/ubc-threejs/?view=terrace) · [Main Mall 南端](https://zijiazhang.github.io/ubc-threejs/?view=southloop) · [傍晚的逆光树叶](https://zijiazhang.github.io/ubc-threejs/?view=veins&light=gold) · [光照对比](https://zijiazhang.github.io/ubc-threejs/compare/)

![Main Mall 橡树与光影](public/compare/after22.jpg)

用 Three.js 和 WebGL 2 在第一人称视角下探索 UBC 温哥华校区。可在地图上选择 17 个推荐起点，沿 Main Mall 穿过 214 棵红橡树，在日间、傍晚和夜晚之间切换，听脚步声和周围的环境声。这是独立制作的非官方项目。

主菜单只读取当前起点和时段的预览。选好地点、时段与画面参数，点击「开始漫步」后才会下载 Three.js 和场景数据。进入时优先加载出生点附近的路面、树木、街具和光照。远处细节会在画面出现后继续加载。建议使用宽带和开启硬件加速的桌面浏览器。性能有限时可选择[流畅画质](https://zijiazhang.github.io/ubc-threejs/?quality=low)。

主菜单和地图不再列出 Acadia Commonsblock、Thunderbird Stadium、UBC Botanical Garden、Wesbrook Village 和 UBC Farm 的快捷起点。仍可步行前往、在地图上选点或使用原来的地点链接。这些区域与校园其他区域使用相同的全校烘焙网格。

[工程学院纪念碑](https://zijiazhang.github.io/ubc-threejs/?view=cairn&light=sun) 的红色凹刻 E 与白色斜面参考了 [UBC 工程学院的正面照片](https://engineering-academicservices.sites.olt.ubc.ca/files/2025/07/Cairn-1.jpg) 和 [UBC 校友杂志的侧面照片](https://magazine.alumni.ubc.ca/sites/default/files/2020-12/7.jpg)。三面碑的底边与朝向按 [UBC 测绘数据](https://github.com/UBCGeodata/ubc-geospatial-opendata/tree/885732d332a20a59143f655c83fb15e1367ebe4d/ubcv/landscape/geojson) 里的三角混凝土轮廓和草坪开口推定，边长约 2.08 米。高度 1.98 米和字槽深度 2.5 厘米按照片估算。

## 比蒂生物多样性博物馆

从[西侧玻璃幕墙](https://zijiazhang.github.io/ubc-threejs/?view=beaty-window)能看到悬挂的蓝鲸骨架。[正门](https://zijiazhang.github.io/ubc-threejs/?view=beaty-door)内侧第二道门略向左偏。沿玻璃走廊前往展厅另一端，绕过栏杆，沿折返坡道进入地下展厅。靠近博物馆时，可点「进入蓝鲸展厅」或按 **E**，在馆内同样可以回到门外。地图搜索「蓝鲸」或「地下展厅」可直达。

[蓝鲸展厅](https://zijiazhang.github.io/ubc-threejs/?view=beaty) · [地下展厅](https://zijiazhang.github.io/ubc-threejs/?view=beaty-gallery)

展厅沿用 UE 校园工程中的 11 组模型，合计 664,124 个三角面，含蓝鲸骨架、标本柜、灯具和家具。网页靠近时加载约 2.25 MB 的内景，远离后释放。两种室外光照模式都使用独立的室内着色器。室内遮蔽按顶点预计算，照明取自 51 个灯位，每个位置最多计算四个主要光源。

## 室外材质与倒影

[查看路沿](https://zijiazhang.github.io/ubc-threejs/?view=verge&quality=high)时，可以沿草坪边缘走动，观察路侧高差、窄带露土和不规则的草簇。网页和 Blender 共用铺砖磨损贴图，按位置调节边角破损、粗糙度、污渍和细裂纹。石材的缺损由材质表现，不影响通行。

精细画质为玻璃保留两张环境反射图。后台拍完六面，生成完整的纹理层级后才将新倒影混入画面，通常用时约 0.42 秒。快速转向时不会显示只更新了一部分的环境图。

## 比较光照模式

两种模式都用全校 1.7 × 1.9 米间距的间接光探针。Main Mall 沿线 307.2 × 1,432 米的区域另有两层地面光照。脚边每像素 5 厘米，中远处及分块加载期间每像素 16 厘米。精细层按位置加载，三个时段与共享天空遮挡共 28.8 MB。桌面端从 29 至 47 米平滑过渡到中距离层，移动端从 7 至 15 米过渡。

在主菜单或右上角设置中选择「混合光照」和「全烘焙」。漫步时按 **L** 可在原地切换，保留时段、朝向和画质。默认使用混合光照。首次切换需要下载所选时段的光照数据。

- 混合光照会跟随相机更新阳光阴影，并在夜间实时计算附近路灯的照明。三个时段都使用烘焙间接光。
- 全烘焙使用预计算的方向光遮挡图、天空与直射光辐照度表、路灯和入口灯的漫反射光场，以及相同的间接光。关闭实时阴影贴图，树影固定，不随风摆动。材质法线、玻璃倒影、高光、室内视差和屏幕空间效果仍随画面更新。
- 全烘焙按位置加载阴影分块，日间、傍晚和夜间合计约 209 MB。全校基础与中距离分辨率为 1.28 米和 32 厘米，近处保留 10 厘米分块，Main Mall 和各地标附近最细达 5 厘米。细栏杆和叶片的投影可能变软。夜间还需下载约 26 MB 的灯光场，解压后占用约 62 MiB 显存。混合光照无需这些额外资源。

[日间树影](https://zijiazhang.github.io/ubc-threejs/?view=scarfe&light=sun&bake=full) · [傍晚逆光](https://zijiazhang.github.io/ubc-threejs/?view=scarfe&light=gold&bake=full) · [夜间入口](https://zijiazhang.github.io/ubc-threejs/?view=portal&light=night&bake=full) · [入口混合光照](https://zijiazhang.github.io/ubc-threejs/?view=portal&light=night&bake=mixed)

## 傍晚与夜间漫步

[Scarfe 前的 Main Mall 步道](https://zijiazhang.github.io/ubc-threejs/?view=scarfe&light=gold) · [玫瑰园黄杨近景](https://zijiazhang.github.io/ubc-threejs/?view=boxwood&light=gold) · [巴伯学习中心西入口](https://zijiazhang.github.io/ubc-threejs/?view=portal&light=gold) · [Orchard Commons 台阶](https://zijiazhang.github.io/ubc-threejs/?view=steps&light=gold)

傍晚档沿用 Blender 的 2026 年 7 月 15 日温哥华时间 20:15。太阳真方位约 294.31°，高度 7.55°。场景网格方位为 294.50°。天空亮斑、实时投影和四次反弹的地面、墙面及间接光使用同一方向。部分门廊和室内有暖光，西入口的局部投光采用无阴影近似。

[Main Mall 夜景](https://zijiazhang.github.io/ubc-threejs/?place=2&light=night) · [夜间入口](https://zijiazhang.github.io/ubc-threejs/?view=portal&light=night) · [巴伯学习中心玻璃护栏](https://zijiazhang.github.io/ubc-threejs/?view=railing)

夜晚档设为 22:30，冷色天光和云层为模拟效果，未按实际月相计算。三档各自烘焙四次间接光反弹。夜间另外按模型中 543 盏路灯的位置预计算静态遮挡，混合模式下浏览器根据表面朝向和距离实时计算灯光衰减、阴影及反光。每处最多计算四盏附近的路灯，深度图只覆盖主要遮挡物，未逐片计算树叶。22:30 时点亮全部窗户，玻璃护栏和雨棚只带微弱边光并保留透明度。窗光在墙面、地面和植被上的漫反射按室内平均亮度参与四次反弹烘焙。每扇窗的色温、窗帘、玻璃倒影和室内视差在浏览器中计算。窗后缺少室内模型的建筑用材质模拟室内空间。

玫瑰园的 9 圈花坛和两段直篱使用单独导出的圆肩造型。其他地点的灌木会在载入时识别完整的二十面体并细分。靠近时，叶簇沿冠面生长，远处由带法线和叶脉的叶片纹理保持细节。

## 操作

| 操作 | 桌面 |
| --- | --- |
| 行走、快走 | WASD 或方向键，按住 Shift 快走 |
| 环顾 | 拖动鼠标 |
| 打开地图 | M |
| 切换时段、开启声音 | 右上角的太阳和扬声器按钮 |
| 切换混合光照与全烘焙 | L |
| 开关烘焙间接光，关闭时切到混合模式 | B |
| 切换界面、全屏、性能统计 | H、F、P |

触屏上，左侧滑动行走，右侧拖动环顾。点击左下角的地图可以选择目的地。

## 画面设置

右上角「漫步设置」可以实时调整画面，也可以返回主菜单更换地点或时段。选择「继续漫步」会回到暂停的位置。浏览器会记住画质、视距、抗锯齿及分辨率。

- **抗锯齿**可选关闭、FXAA、SMAA、TAA 或 TAA + SMAA。精细画质默认用 TAA 稳定行走时的树叶和细线。流畅画质默认关闭抗锯齿，选择 TAA 或组合模式时会分别使用 FXAA 或 SMAA。缺少浮点渲染支持时，手动开启抗锯齿会使用 FXAA。
- **渲染分辨率**可自动调整，也可按设备原生像素的 50% 到 200% 缩放。百分比同时作用于宽和高。实际尺寸受显卡和设备的像素上限约束，生效的分辨率和抗锯齿模式显示在选项下方。通常上限为 829 万像素。iPhone 和 iPad 上精细画质有多层后期缓冲，因此上限约 131 万像素，流畅画质约 210 万像素。
- 带 `?place=` 或 `?view=` 的直达链接会跳过菜单。可以用 `?aa=taa-smaa&scale=150` 预选参数。

### iPhone 和 iPad

触屏默认使用流畅画质。快速转动时会优先加载脚边和当前可见区域，远处建筑先显示轮廓，视角稳定后补齐细节。三个时段共用光照纹理空间。标准与远景的距离不变，红橡叶片和叶脉保留原图，部分地面、树皮和外墙使用较小贴图，阴影分辨率也有所降低。

如果浏览器报告图形渲染中断且页面仍在，可点「用流畅画质回到原位」恢复站位、朝向和时段。此次恢复不会覆盖保存的偏好。若系统已关闭整个页面，可从[流畅画质入口](https://zijiazhang.github.io/ubc-threejs/?quality=low&aa=off&scale=auto&range=standard)重新开始。

## 本地运行

使用 Node.js 24，进入仓库目录后执行

```sh
npm ci
npm run dev
```

在浏览器中打开终端显示的本地地址。场景需要通过 HTTP 或 HTTPS 加载。

- `npm run build` 在 `dist/` 生成可部署到子目录的静态站点。
- `npm run preview` 在本地预览构建结果。
- `npm test` 在构建后检查资源完整性及近远景玻璃分组，随后自动启动临时预览服务，用本机安装的 Chrome 进行漫游测试，截图写入 `test-results/`。

- `npm run test:museum` 验证馆内步行、折返坡道、上下楼层、玻璃反射过渡、快捷进出和卸载资源。支持 `ENGINE=webkit` 与 `BAKE=full`。
- `npm run test:taa` 固定相机和风，检查八个采样位置与连续 16 帧的明暗变化，同时检测画面细节，覆盖混合和全烘焙模式。
- `npm run test:ios` 使用桌面 Chrome 模拟 iPhone，检查连续触控转向、横竖屏切换、切换时段和强制中断后的恢复。设置 `ENGINE=webkit` 并安装 Playwright WebKit 后可用桌面 WebKit 复查转向和时段切换。设备模拟无法复现系统内存限制。
- `npm run test:menu` 检查菜单首屏请求、时段选择、移动端布局、暂停和换地点。
- `npm run test:display` 检查分辨率、抗锯齿、全屏和设置持久化。
- `npm run measure` 在空缓存的 Chrome 中测量首帧、原地停留、向前快走、转身及切换时段的累计资源量，保存截图和请求明细到 `test-results/stream/`。设置 `URL` 可以测试已部署的站点。

## 按位置加载

以 1440 × 860 桌面浏览器、默认 Main Mall 日间出生点为例，本地构建从开始到可以行走约需 50 MiB，此前约 192 MiB。这里按浏览器报告的资源响应体字节数统计。原地停留时，当前视野内的远处细节、投影以及周围的高清材质仍会继续下载。停留约 4 秒后的本地累计值约 114 MiB。实际用量取决于视角、路线、网络和缓存。

- 地形、街具、植被和三套烘焙光照分开索引。路灯数据只在进入夜晚时加载。移动每 8 米更新附近的资源，转身时优先加载新视野。地图跳转会优先准备目的地的碰撞和地面数据。
- 透光叶片、法线和脚下的地面使用原始贴图。远处表面先使用从原图提取的纹理层级，靠近时加载原分辨率。大图被切成不超过 960 KiB 的分片，按顺序拼回原文件再解码。
- 更远的建筑、地形和光照等待精细块时使用已有轮廓、测绘地形和基础光照衔接。桌面精细画质的雾化终点仍为 745 米，阴影相机远平面仍为 240 米。

## 资源及发布

主菜单的 66 张分时段预览来自真实场景。构建后运行 `node tools/menu-previews.mjs` 可重新拍摄，完成后再次构建。

网页从模块化 Blender 主场景读取 434 栋建筑、266 个地块、街具、树位以及 96 处花坛。Main Mall 沿用 UE5 红橡网格，位置、树高和朝向来自新版测绘数据。网页复用原有扫描贴图和天空全景。建筑与街具分区后，浏览器使用 `src/tile-codec.js` 无损还原网格。

`public/` 已包含全部运行资源。仅在重新导入场景时才需要源工程及专用模型，参见[导入、烘焙和校验](tools/campus/README.md)。

推送到 `main` 会触发 [GitHub Pages 工作流](.github/workflows/pages.yml)。Ubuntu 构建任务检查关键文件和站点体积后发布 `dist/`。也可以在 Actions 中手动运行。

素材和数据各有授权条件，请参阅[来源与署名](https://zijiazhang.github.io/ubc-threejs/credits.html)、[橡树叶贴图许可](public/trees/red-oak/LICENSE-leaf.txt)和[第三方软件许可](public/THIRD-PARTY.txt)。
