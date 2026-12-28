# UBC Vancouver 校园漫步

[进入校园](https://zijiazhang.github.io/ubc-threejs/) · [图书馆花园平台](https://zijiazhang.github.io/ubc-threejs/?view=terrace) · [Main Mall 南端](https://zijiazhang.github.io/ubc-threejs/?view=southloop) · [傍晚的逆光树叶](https://zijiazhang.github.io/ubc-threejs/?view=veins&light=gold) · [光照对比](https://zijiazhang.github.io/ubc-threejs/compare/)

![Main Mall 橡树与光影](public/compare/after22.jpg)

用 Three.js 和 WebGL 2 在第一人称视角下探索 UBC 温哥华校区。可在地图上选择 21 个推荐起点，沿 Main Mall 穿过 214 棵红橡树，在日间、傍晚和夜晚之间切换，听脚步声和周围的环境声。这是独立制作的非官方项目。

主菜单用所选起点的实景照片铺满屏幕，下方依次是起点名称、一排 21 个起点的小图、日间 / 傍晚 / 夜晚（Day / Sunset / Night）和「开始漫步」（Start walk）。小图可以点、左右滑或用滚轮翻，名称旁的箭头和键盘左右键换到相邻的起点，手机上在照片上左右滑也可以。「All 21」把小图展开成带名称的列表，选中一个后收起。画面设置收在右上角的「Graphics」一行里，见[画面设置](#画面设置)。在量过的六种屏幕上（1440 × 900 和 1920 × 1080 的窗口，竖放的 412 × 892 和 360 × 640，横放的 892 × 412，820 × 1180 的平板），「开始漫步」不用滚动就在屏幕内。

打开主菜单时先读取所选起点和时段的照片，照片到了才读取那一排小图（每张约 6 KB）和左右相邻两个起点的照片，这样换到旁边的起点不用等。浏览器开启了省流量时不预读相邻的照片。选好地点、时段与画面参数，点击「开始漫步」后才会下载 Three.js 和场景数据。进入时优先加载出生点附近的路面、树木、街具和光照。远处细节会在画面出现后继续加载。建议使用宽带和开启硬件加速的桌面浏览器。性能有限时可选择[流畅画质](https://zijiazhang.github.io/ubc-threejs/?quality=low)。

主菜单和地图不再列出 Acadia Commonsblock、Thunderbird Stadium、UBC Botanical Garden、Wesbrook Village 和 UBC Farm 的快捷起点。仍可步行前往、在地图上选点或使用原来的地点链接。这些区域与校园其他区域使用相同的全校烘焙网格。

[工程学院纪念碑](https://zijiazhang.github.io/ubc-threejs/?view=cairn&light=sun) 的红色凹刻 E 与白色斜面参考了 [UBC 工程学院的正面照片](https://engineering-academicservices.sites.olt.ubc.ca/files/2025/07/Cairn-1.jpg) 和 [UBC 校友杂志的侧面照片](https://magazine.alumni.ubc.ca/sites/default/files/2020-12/7.jpg)。三面碑的底边与朝向按 [UBC 测绘数据](https://github.com/UBCGeodata/ubc-geospatial-opendata/tree/885732d332a20a59143f655c83fb15e1367ebe4d/ubcv/landscape/geojson) 里的三角混凝土轮廓和草坪开口推定，边长约 2.08 米。高度 1.98 米和字槽深度 2.5 厘米按照片估算。

## WebGPU 性能对照

主菜单默认使用 WebGPU。浏览器没有 WebGPU 接口或初始化失败时，自动改用原版 WebGL。可在主菜单「Graphics」面板 System 一组的 Renderer 手动选择，也可通过 `?renderer=webgpu`、`?renderer=webgl2` 或 `?renderer=original` 指定。原版桌面端可在 Quality 画质和 Advanced post-processing 开启时单独切换 Auto exposure。[WebGPU 对照](https://zijiazhang.github.io/ubc-threejs/?renderer=webgpu&view=mall-crossing&place=2&light=sun&quality=high&range=long&lod=high&scale=100&debug=1&aa=off&reflection=baked&bake=on&off=&on=) 和 [WebGL 2 对照](https://zijiazhang.github.io/ubc-threejs/?renderer=webgl2&view=mall-crossing&place=2&light=sun&quality=high&range=long&lod=high&scale=100&debug=1&aa=off&reflection=baked&bake=on&off=&on=) 使用 Three.js WebGPURenderer 的两个后端。链接固定为 Main Mall 日间同一机位、精细远景、100% 分辨率、预制反射，关闭抗锯齿和移动端可选后期，保留自动曝光。左上角显示实际后端。若设备无法启动 WebGPU，可手动改用 WebGL 2。

两种对照模式共用 TSL 材质和光照，使用原版的间接光探针、5 cm 地面细节、WebP 表面光照、逐墙反射、喷泉倒影、路灯和博物馆室内灯光数据。WebGL 原版保留流畅和精细两种综合画质。

WebGPU 和 WebGL 2 对照版的主菜单与漫步设置都提供四档 LOD 预设。点「查看距离」可以[逐类比较四档的距离](https://zijiazhang.github.io/ubc-threejs/?renderer=webgpu&menu=1&panel=lod&lod=high&range=long)。切换预设只调整模型细节，保留视距、阴影精度、倒影、抗锯齿、分辨率和光影开关。漫步时可在同一机位切档，调试信息显示当前预设和实际绘制的三角形数。

「模型距离」（Model distance）决定四档各用哪组距离：「近」是手机的自动值，「远」是电脑的自动值，两种设备都可以改选，漫步时立即生效。下表是手机在「精细」预设、近距离和远景下的目标距离。「极致」对应原滑块的最大值。标准视距限制部分模型的可用范围。分级有过渡区间，近处碰撞和可通行的入口始终优先。视野、分块加载进度、实例数量和内存预算都会影响实际可见细节。

| 模型 | 精细切换距离（米） | 规则 |
| --- | --- | --- |
| 建筑 | 34 / 68 / 83 / 780 | 近处入口、可升级的前方精模、精模保留上限、远景轮廓 |
| Beaty 展厅 | 160 / 200 | 按展厅占地边界加载和释放 |
| 街景大构件、街具和铺装、小构件和倒角 | 366 / 142–212 / 60–118 | 三层各自叠加。网格越密集，后两层消失得越近 |
| 道路与地形 | 790 / 838 | 按地块边界加载和释放，未到齐时显示备用地形 |
| 主轴橡树 | 25 / 57 / 119 / 780 | 精细、中等、简化树冠和远景贴片。极致档还会在 20 米内显示最高精度枝干 |
| 普通乔木 | 61 / 156 / 780 | 精模、中模、远景贴片 |
| 灌木 | 24 / 56 / 185 | 精模、中模、远景贴片。低矮植株更早淡出 |
| 草本和景石 | 15 / 44，45 / 150 | 分别为精模和中模的目标范围 |
| 花坛 | 18 / 140 | 按植株尺寸切换到交叉贴片 |
| 草坪 | 5.6 / 20 / 48 / 108 | 最密草层、近、中、远草块 |

链接中的 `lod=low`、`balanced`、`high`、`ultra` 分别对应流畅、均衡、精细和极致。旧版 JSON 米数和 `triangles` 记录按「旧配置」读取，选用并保存预设后由新档位替代。`shadow=512` 到 `4096` 直接指定每级阴影贴图的边长。不写或写 `auto` 时，对照版按 `quality=low` 和 `quality=high` 取值，手机和平板为 768 或 1536 像素，桌面为 2048 或 4096 像素。`pixels=0.7`、`1`、`1.3`、`2.5`、`4`、`8.3` 指定像素上限（百万），`reach=near` 或 `far` 指定模型距离，`textures=small` 或 `full` 指定纹理，不写或写 `auto` 时由设备决定。缺少独立 LOD 或视距设置的旧链接会按原画质初始化。

在「细节与光影」中可逐项测试，手机还可点「增强光影」。[WebGPU 傍晚示例](https://zijiazhang.github.io/ubc-threejs/?renderer=webgpu&view=mall-crossing&place=2&light=gold&quality=high&range=long&lod=high&scale=125&debug=1&aa=fxaa&reflection=baked&bake=on&off=&on=fog,bloom,ao,exposure) 开启全部光影选项。像素上限为自动时，iPhone 在两种对照模式手选 125% 或 150% 及以上，上限从 655,360 分别提高到 983,040 和 1,310,720。安卓的自动上限与桌面相同。可在分辨率下方查看实际尺寸。

- 两种对照模式均支持两级实时阴影。标准视距的阴影最远到 175 米，远景到 240 米。WebGPU 下，再远处的地面、墙面、屋顶和树接着使用预先算好的日间与傍晚太阳阴影，见[远处的太阳阴影](#远处的太阳阴影)。关掉「远段阴影」会停止远段投影，保留贴图空间以便即时切换。
- 开启实时阴影和体积光后，WebGPU 可在日间或傍晚沿视线采样阴影 24 次。关闭「体积光阴影采样」则使用与 WebGL 2 对照相同的屏幕空间光束。自动曝光、辉光、环境遮蔽和光束可分别对比，夜晚暂停体积光。
- WebGPU 默认提前编译常见树木、街具和建筑的材质变体。更改「着色器预热」需重新载入。可用 `off=prewarm` 做对照，用 `off=farShadows,volume` 关闭远段阴影与体积光阴影采样。预热会延长启动，仍可能遇到分块解压和上传造成的停顿。

等待「加载」与「排队」归零、WebP 光照就绪后观察 FPS 和帧间毫秒数。调试信息会显示近 5 秒超过 33 毫秒的帧数和最长耗时。走动后也可打开设置点「原位对照」，在同一位置和方向、相同画质下重新载入另一后端。重载会清空渲染资源，比较持续掉帧时请用两个后端各走一遍相同路线。运行 `npm run build` 后，用 `npm run test:gpu` 验证实际后端、固定机位绘制量、光照页、墙面反射和触屏转向，用 `npm run test:gpu-settings` 验证设置和原位切换。用 `npm run test:gpu-walk` 沿 Main Mall 步行 25 秒并记录新建渲染管线、解压量和帧间隔，可设环境变量 `DISABLED=prewarm` 作对照。测试使用桌面 Chrome，手机视口模拟无法反映真机性能。

## 演示影片

主菜单里「开始漫步」旁边的「Play film」播放一段约一分钟的影片（窗口不够宽时，这个按钮在右上角「Graphics」一行的下方），也可以用 [`?demo=1`](https://zijiazhang.github.io/ubc-threejs/?demo=1) 直接打开。影片就是漫步本身：同一套渲染，同一套按位置加载，只是镜头沿事先定好的轨道走。全程是傍晚，从第一帧到最后一帧是一个镜头，中间没有切换，没有暗场，也没有加载画面。画质用主菜单里当时的设置。按任意键或点一下屏幕就结束，这时的结果标明「incomplete」。

这一个镜头长 68 秒，分前后两段，各量一件事，不合成一个总分。

- **Slow pass（慢行）** 43 秒，130 米，最快不超过跑步的速度（4.25 米/秒）。镜头从巴克喷泉的水面上方起步，对着学习中心向后退，钟楼随之进入画面；然后越过图书馆花园，转向科纳图书馆的玻璃立面，到 Main Mall 上右转，在橡树下向北走。四处的名字在镜头到达时出现，几秒后隐去。标题卡片后面只把第一个画面备齐；影片开始后，镜头还在喷泉时就按轨道的先后把前面要用的街道文件和地面提前取来（见下文）。这一段量的是设备画得多快。
- **Fast flight（飞行）** 25 秒，349 米，接在慢行后面，不切换：镜头加速，从橡树下升到树冠之上，沿 Main Mall 以最高约 23 米/秒飞向玫瑰园，在平台和停车楼屋顶上方约 28 米处越过，再降到墙外的草坡上方，停在玫瑰园以北 58 米、高出平台 11 米的地方，对着海和山。这一路事先什么都不加载，只有终点在起飞时提前请求，量的是加载跟不跟得上。

点击之后先载入场景，和从巴克喷泉开始漫步一样。然后标题卡片再等第一个画面完整：周围的模型和贴图、表面光照的各页、玻璃幕墙的反射、反射图都已到位，淡入和光照向外铺开也都停了，再没有因为新到的东西重画阴影或卡一帧。卡片上写着正在等什么。镜头的起点离漫步的起点不到 10 米，朝向也差不多，所以要等的通常只是场景载入时没有等的那一点。最多等 12 秒；等的东西 4 秒没有任何进展，或者数据到齐后画面还在变而且超过约 3 秒，也照样开始，结果页会写明当时差什么。影片不再事先把各处走一遍。

慢行时东西会像走路时一样陆续出现。漫步按位置加载的那一圈（脚下的地面、近处的铺装和街具、最近的建筑立面）每走 8 米请求一次；从第 22 秒镜头朝前看起，影片把这个请求点放在轨道上最多一秒半之后的位置，最远 6.4 米，起飞前收回。漫步本来就允许请求点落后行人 8 米，并为此留了 10 米余量；6.4 米也不超过手机在镜头周围多留的那一圈，所以不会有东西取来又丢掉。按视野加载的部分（进入画面的建筑、街道分块、光照页、幕墙反射）仍然跟着镜头本身，手机上的各项上限没有动。

在慢的网络上光靠这些不够。手机只留当前画面用得着的东西，镜头到了才请求；科纳图书馆前那片一块块铺的地砖有八个文件，缺一部分时就是一地碎片，露出下面深色的垫层，缺得多时整片发黑。所以影片另外做几件事，都只在影片播放时生效，手机上的各项上限仍然不动。

- 从第一帧起，影片用自己的一条传输，按轨道的先后把慢行沿途的街道文件原样取回，最多存 10 MiB；漫步请求到其中某个文件时直接拿走，不再走网络。轨道两侧 44 米内的地面同时算作近处，提前加载并保留。
- 那片地砖的八个文件按名字点出。两个大分块从第一帧起加载并保留；六个小件分包从第 14 秒（喷泉已离开画面）到第 40 秒（地砖已在镜头身后）解压并保留，照常计入街具的 24 MiB 限额。手机上，这片地砖要等八个文件到齐才画出来；到齐之前看到的是地面自己画的铺装，完整，有光照。
- 起飞时请求终点的地面：镜头停下处和它看过去 240 米以内、两侧各 120 米（24 个文件，1.3 MB），以及停下的镜头前方 60 米内的街道文件。起飞到终点之间的路上仍然什么都不提前取。飞行中没有人在地上走，所以不再请求行人脚下的那一圈（近处的街道分块、近处的光照页、建筑底层），只按视野加载。最后一个画面停 3 秒；这时终点的地面还没到齐就再等，最多多等 5 秒。
- 按位置加载的次序里有四处在慢网络上吃亏，影片播放时一并改掉：周围那一圈数据请求了三分之一秒还没回来时，按视野加载的搜索不再干等；一次传输 12 秒没有回应或者 15 秒没有新数据、而且这段时间别的传输也都没有动静，就放弃重来（只是在慢网络上排在别的文件后面的不算，但自己整整一分钟没有动静也放弃）；同一圈里先取大的街道分块，再取它上面的小件；表面光照页上标为“被铺装盖住”的地面，在那块铺装还没到时保留没有光照页时的亮度，不再发黑。漫步时这四项也默认生效（见[手机和平板](#手机和平板)），链接加上 `?fast=0` 可以关掉；WebGL 原版上只在影片里生效。

有一处没有动：第 20 到 23 秒画面下方那条浅蓝灰色的长平台是下沉花园的混凝土步道，镜头在它上方 7 米，这个距离上手机的表面光照页铺不到它，它就只有一个平的颜色。要它不出现，只能让镜头看别处。

手机上同一时刻只有一张反射图。影片里换图时旧图一直留到新图读完，再在一帧里换上，不像漫步那样先淡出到没有反射。图按路段选：喷泉的那张用到第 20 秒；这时镜头正看向花园北侧，画面里没有近处的水和玻璃，换成科纳图书馆的那张；第 34 秒起和漫步一样用离镜头最近的一张。

每一帧都计入，两段都是。一帧里除了画图还做了什么也记下来：解压了文件（或者周围那一圈数据到了）、有新的模型或贴图传上显卡（包括写进图集的光照页和幕墙反射）、编译了新的着色器。每段的几行读数是：「Slowest 1 %」最慢 1% 的帧的平均帧率；「Longest frame」最长的一帧、它在哪里、那一帧里做了什么；「Freezes」四分之一秒以上的帧有几个、合计多久、其中各有几帧在做上面哪一样；「Quiet frames」是本帧和前一帧都只画图的那些帧的帧率，也就是没有东西到达时设备画得多快，这样的帧合计不足 5 秒时不给数字；「Arrived on the way」是有东西到达的帧数和各是什么，什么都没到达时写「nothing: every frame only drew」。

各项的算法与[调试信息](#调试与内存)里的相同：一帧的时间是它与前一帧的间隔，平均帧率是帧数除以经过的时间。曲线每秒一个点，阴影延伸到这一秒里最慢的一帧，竖线标出四处地点、起飞和到达，画面停住的时段用红色竖条标出，有多久就有多宽；地名放不下时只写编号，曲线下面一行列出编号对应的地名。平均帧率贴着屏幕刷新率时会写明：这时设备还有余量，数字不是它的上限。影片在每台设备上一样长。一帧无论多长，影片最多前进四分之一秒，不会跳过去；欠下的时间在之后的帧里补回，补的时候影片最多快四分之一，补齐为止。画面停住过的话，结果页标题下面有一句话写明停了几次、合计多久、影片为此加快了多少秒；实在补不回来时写明这一遍用了多久。

飞行一段另有几项加载读数。

- 「Unpacked on the way」是起飞之后解压出的场景文件的数据量。这是漫步自己的计数，每种浏览器都有。
- 「Fetched」是起飞之后浏览器取回的文件数、压缩后的字节数，以及从起飞到最后一个文件到达之间的平均速率，取自浏览器的资源计时；起飞时为终点提前取的文件也在内。浏览器不肯给大小的文件只计个数并写明有几个（Safari 对取自缓存的文件、别的服务器上的文件常常不给）。给了大小时，下一行「Of that」分开写来自网络和来自浏览器缓存的部分。
- 「Queue empty」：镜头慢到跑步的速度（4.25 米/秒）算到达。到达之后第一次整整一秒既没有待发的请求、也没有在途的文件，就算队列空了，这里写它距到达多少秒。它说的是请求，不是画面。到达之前已经空了时写「before the camera arrived」，60 秒还没空也照实写。此后镜头慢慢移动的最后几米再请求的数据，和平时走路时一样，不算在内。
- 「Areas requested」：漫步每移动 8 米请求一次周围的数据。这里写请求的次数、最慢的一次用了多久，以及数据备好时镜头已经又飞出多远。
- 「Longest queue」是排队和在途的文件数的最大值。

「Click to first film frame」是从点击（或打开链接）到影片第一帧的时间，分成载入场景和备齐第一个画面两段。最后列出渲染方式、渲染尺寸、画质设置（地址里带 `?fast=1` 时末尾多一个「Fast」）、显卡名称（浏览器肯给的时候）、浏览器和日期。「Copy as text」把整页结果复制成文字，三个按钮分别是再播一遍、从镜头停下的地方开始漫步、回到主菜单。

穿过几座建筑的那部影片（`?demo=inside`，只在电脑上）准备得更多。标题卡片后面，镜头先从终点到起点把整条路线逐处站一遍，通常半分钟左右、最多一分钟，进度条照实走：到一处就请求那里周围和画面里的东西，每个模型只画一次，让它的数据先上显卡；几座建筑的底层同时加载。然后第一个画面最多再等 4 秒。路线是从轨道算出来的，镜头改了不用另做清单。影片期间漫步放掉的东西不释放，留在 `src/film-shelf.js` 里，镜头再到时直接放回去；影片离开页面时全部释放。没有变化的模型照上一帧的记录直接画（`src/gpu-steady.js`，每 32 帧仍按 three.js 自己的办法核对一次）。镜头每帧都略微变焦，树木、花坛、海边树林和水池倒影不再因此每帧重选重画；阴影图跟着镜头重画，新到的东西最多等四分之一秒才进阴影。画面分辨率和各项画质没有动。其中记录重画、阴影图最多等四分之一秒和留住放掉的东西，漫步也在用，见下文的 `?fast=0` 一节。

宽屏上下有电影的黑边，镜头相应放宽，黑边之间看到的就是镜头设计的画面。竖放的手机没有黑边，改用更广的视角，标题卡片上提示横过来看，不会锁定方向。影片的代码只在点播放时下载，平时漫步每一帧只多一次判断。

镜头在玫瑰园飞得高是有原因的。手机飞快到达时，平台和停车楼屋顶的铺装要等镜头很近才加载，在这之前露出的是铺装下面的楼板，而楼板在光照页里几乎全黑（烘焙时它被铺装盖着）。光照页只作用到镜头周围 40 米，所以镜头在高处越过，朝外看而不朝下看：平台和屋顶在画面里时都在 40 米以外，停下时它们在镜头身后。远处细节补上来的过程看起来怎样，影片量不出来，只能用眼睛看。

## 调试与内存

在[主菜单](https://zijiazhang.github.io/ubc-threejs/?menu=1&debug=1)开启「调试信息」，也可以在漫步设置中开关或按 **P**。左上角显示帧率、绘制量、WebGL 资源估算、分块加载队列、解压速率和当前位置。资源估算的峰值从本次页面创建渲染器起算。模型、纹理和渲染缓冲以 MiB 计，不含 CPU 副本、解码临时内存、画布和驱动开销。解压速率表示每秒解出的数据量。调试开启时，最近一次采样会定期覆盖保存在本机。网页意外退出后，可从主菜单展开「上次调试记录」查看最后成功保存的读数。

「Frame」是相邻两帧的间隔，「Update」与「Submit」是 CPU 更新场景和提交绘制的时间，「GPU」是显卡画一帧的时间，每次刷新约 0.75 秒，显示其间抽测各帧的平均值和峰值。抽测约每 0.12 秒一次，只在调试开启时进行。WebGPU 统计各渲染通道实际占用的时间，不含贴图上传、复制和生成 mipmap。WebGL 只能统计从第一条到最后一条绘制命令的时间，显卡等待 CPU 的空档也算在内，所以显示为上限「GPU ≤」。它与 Submit 接近时，只说明显卡用时不超过这个数，不代表瓶颈在显卡。同时运行的其他显卡任务会让读数变大。浏览器不提供显卡计时时显示「GPU ≈」，即 Frame 减去 CPU 时间的粗略估算：等待屏幕刷新或处理刚加载的数据时偏大，显卡与 CPU 同时工作时偏小。

「Avg」一行是本次停留的平均帧率，「1% low」和「0.1% low」是最慢的 1% 和 0.1% 的帧的平均帧率，最后是已统计的时长。下方的曲线每秒一个点，画的是这一秒的平均帧率，曲线下方的阴影延伸到这一秒里最慢的一帧。曲线先显示最近 1 分钟，逐渐加长到最近 5 分钟，统计也只算这 5 分钟。每次出现加载画面后重新开始，加载画面结束后头 2 秒的帧不计入，因为那时还在准备刚载入的内容。打开菜单或切到后台的时间也不计入。站在原地几分钟，曲线慢慢下降多半是设备发热降速，突然的下探则是卡顿。帧数还不够 100 或 1000 帧时，两个 low 显示「–」。行走中不经过加载画面的设置改动会接着同一段统计，曲线上能直接看到前后差别。关掉再打开调试信息会重新开始。iPhone 的时钟只精确到整毫秒，所以 60 帧时 low 显示 59、120 帧时显示 111 是正常的，不是卡顿。帧率比这一段刚开始时低三分之一以上时，面板会多出一行 Start，写着刚开始时的帧率、显卡时间、三角形数、几何体数和贴图数。数量没变而显卡时间变长，是设备自己降速（多半是发热）；数量变多，是后来加载进来的内容更重。

不管写不写 `?fast=0`，调试信息里都多出几行，说明最慢的几帧在做什么。「Slowest of the stay」下面是本次停留（加载画面之后）最慢的三帧，「Slowest of the last 5 s」是最近 5 秒里另外最慢的三帧，只列 50 毫秒以上的。每行形如 `1:23 · 412 ms = update 6 + submit 31 + tile 24 + wait 351 · 2 shaders 71 K · 1 pipeline in the frame · GPU site 1_4_0.bin · calls 338 · 2.6 MiB buffers · shadow map`：前面是它出现在停留的第几分几秒和这一帧的间隔；等号后面是网页自己的脚本按种类用掉的毫秒数，update 和 submit 是这一帧的更新和绘制，tile 是整理街道分块，ground 是地形分块，house 是建筑和外围地图分块，light 是光照页和光照坐标，lawn 是种草，wait 是余下的、网页脚本没有在做事的时间（等显卡或浏览器）；圆点后面是这一帧里新做出来的东西：three.js 新写的着色器个数和总字符数，在一帧中间要的管线个数（in the frame，会让画面停住）和交给显卡在一旁编译的个数（beside），最后一条管线是哪种材质、哪个物体的，calls 是这些调用本身占的毫秒数，新建的顶点缓冲和贴图各多少 MiB，到达并解包的文件多少 MiB，这一帧是否重画了阴影图（shadow map），held 是画完之后网页又过了多少毫秒才能做下一件事，card 是要过管线的那一帧从开始到显卡做完的毫秒数。读法：wait 很大而且有「in the frame」，是一帧中间编译管线；wait 很大但只有「beside」，说明这个浏览器并排编译时也让画面等着；tile、ground、house 大，是脚本整理内容；submit 大而且有 shaders，是 three.js 在写着色器；什么都没有只有 wait，是显卡或浏览器自己的事。最后一行「In the walk」是加载画面之后累计的管线个数、着色器个数和失败后等待重试的加载次数。

用 WebGPU 而且没有写 `?fast=0` 时，后面还有两行。`Shaders · ready 217 of 217 in 11 s behind the loading screen · in the walk 0 made, 0 made again`：加载画面后面备好了几种内容（每种是一种材质配一种顶点格式）、一共几种、用了多久；这次停留里又做了几条管线，其中几条是以前做过、又做了一遍的，两个数都应该是 0。第一个数小于第二个数，说明碰到了时间上限，余下的留到漫步中再做。`Pipelines · 100 made there, 0.05 s each · slowest 0.6 s Campus terrain base Shore ground · writing them 2.1 s`：加载画面后面编译了几条管线、平均每条等多久（这台设备编译一条管线的价钱）、最慢的一条多久和属于什么，以及 three.js 写着色器文本一共用了多久。更换抗锯齿之类再次出现加载画面时，这两行换成新的一次；那一次没有东西要做就保留原来的。「made again」只在调试信息开着的时候数。

在「细节与光影」中可以单独调整建筑、街具、铺砖、高清材质、植被、两种精细光照、阴影与反射。建议用相同起点、画质和路线，从「全部关闭」开始，一次只开启一项。点「完成」并开始漫步后应用并记住设置，重新载入可以释放之前的资源。「继续漫步」会保留当前场景和原有设置。用「恢复默认」重新开启所有选项。

## 比蒂生物多样性博物馆

从[西侧玻璃幕墙](https://zijiazhang.github.io/ubc-threejs/?view=beaty-window)能看到悬挂的蓝鲸骨架。[正门](https://zijiazhang.github.io/ubc-threejs/?view=beaty-door)内侧第二道门略向左偏。直接步行进出，沿玻璃走廊前往展厅另一端，绕过栏杆，沿折返坡道进入地下展厅。也可从地图直达。

[蓝鲸展厅](https://zijiazhang.github.io/ubc-threejs/?view=beaty) · [地下展厅](https://zijiazhang.github.io/ubc-threejs/?view=beaty-gallery)

展厅沿用 UE 校园工程中的 11 组模型，合计 664,124 个三角面，含蓝鲸骨架、标本柜、灯具和家具。实体展品与校园共用太阳和间接光，保留 51 个灯位的局部照明。全校场景中按 5 厘米、12 样本、4 次反弹重算了馆内光照，鲸骨的 6 页光照按共用顶点合并，避免肋骨上的接缝。

## 可以走进去的一层

除 Beaty 博物馆外，下列建筑的一层可以从敞开的大门直接走进去：

| 建筑 | 大门 | 室内 |
| --- | --- | --- |
| 地球科学楼（ESB） | [Main Mall](https://zijiazhang.github.io/ubc-threejs/?view=esb-door) | [中庭](https://zijiazhang.github.io/ubc-threejs/?view=esb)、上层走廊，隔着玻璃看[展廊](https://zijiazhang.github.io/ubc-threejs/?view=esb-gallery) |
| 校友中心（Robert H. Lee Alumni Centre） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=alum-door)，另有北、西、东三处门 | [大堂](https://zijiazhang.github.io/ubc-threejs/?view=alum)、[木楼梯](https://zijiazhang.github.io/ubc-threejs/?view=alum-stair)、[咖啡座](https://zijiazhang.github.io/ubc-threejs/?view=alum-cafe)、二层和地下大厅 |
| Koerner 图书馆 | [Main Mall](https://zijiazhang.github.io/ubc-threejs/?view=klib-door) | [三层大厅](https://zijiazhang.github.io/ubc-threejs/?view=klib)、[学习区](https://zijiazhang.github.io/ubc-threejs/?view=klib-commons)、四层前厅 |
| 可持续发展研究中心（CIRS） | [北门](https://zijiazhang.github.io/ubc-threejs/?view=cirs-door)，另有南门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=cirs)、[餐吧](https://zijiazhang.github.io/ubc-threejs/?view=cirs-market)、通往二层的楼梯 |
| 学生中心（AMS Student Nest） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=nest-door)，另有北、东、西共四处门 | [Agora](https://zijiazhang.github.io/ubc-threejs/?view=nest)、[Agora 底层](https://zijiazhang.github.io/ubc-threejs/?view=nest-agora)、[餐饮区](https://zijiazhang.github.io/ubc-threejs/?view=nest-food) |
| 巴伯学习中心（Irving K. Barber） | [东门](https://zijiazhang.github.io/ubc-threejs/?view=barber-door)、[西门](https://zijiazhang.github.io/ubc-threejs/?view=barber-west)，另有东南角和咖啡馆的门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=barber)、[老厅](https://zijiazhang.github.io/ubc-threejs/?view=barber-hall)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=barber-cafe) |
| 陈氏演艺中心（Chan Centre） | [正门](https://zijiazhang.github.io/ubc-threejs/?view=chan-door)，另有旁门、北门和二层露台门 | [圆厅](https://zijiazhang.github.io/ubc-threejs/?view=chan-rotunda)、[玻璃大厅](https://zijiazhang.github.io/ubc-threejs/?view=chan)、[吧台](https://zijiazhang.github.io/ubc-threejs/?view=chan-bar) |
| 水上运动中心（Aquatic Centre） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=aqua-door)，另有北门 | [泳池](https://zijiazhang.github.io/ubc-threejs/?view=aqua)、[休闲池](https://zijiazhang.github.io/ubc-threejs/?view=aqua-leisure)、[走廊](https://zijiazhang.github.io/ubc-threejs/?view=aqua-corridor) |
| 森林科学中心（Forest Sciences Centre） | [西南门](https://zijiazhang.github.io/ubc-threejs/?view=fsc-door)，另有西北门 | [中庭](https://zijiazhang.github.io/ubc-threejs/?view=fsc)、[自习区](https://zijiazhang.github.io/ubc-threejs/?view=fsc-study)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=fsc-cafe)、楼上走廊 |
| 赫布楼（Hebb Building） | [East Mall](https://zijiazhang.github.io/ubc-threejs/?view=hebb-door)，另有北、南两处门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=hebb)、[休息区](https://zijiazhang.github.io/ubc-threejs/?view=hebb-lounge)、[教室](https://zijiazhang.github.io/ubc-threejs/?view=hebb-class) |
| 凯泽楼（Fred Kaiser Building） | [Main Mall](https://zijiazhang.github.io/ubc-threejs/?view=kaiser-door)，另有东门 | [中庭](https://zijiazhang.github.io/ubc-threejs/?view=kaiser)、[二层走廊](https://zijiazhang.github.io/ubc-threejs/?view=kaiser-gallery) |
| 人类学博物馆（MOA） | [正门](https://zijiazhang.github.io/ubc-threejs/?view=moa-door) | [大展厅](https://zijiazhang.github.io/ubc-threejs/?view=moa)、[从展厅回望](https://zijiazhang.github.io/ubc-threejs/?view=moa-hall)、[商店](https://zijiazhang.github.io/ubc-threejs/?view=moa-shop) |
| 阿拉德楼（Allard Hall，法学院） | [East Mall](https://zijiazhang.github.io/ubc-threejs/?view=allard-door)，另有南、东、北门和两处院子门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=allard)、[中庭](https://zijiazhang.github.io/ubc-threejs/?view=allard-forum)、[学生休息区](https://zijiazhang.github.io/ubc-threejs/?view=allard-student)、教室走廊 |
| 果园宿舍（Orchard Commons） | [西面北侧的门](https://zijiazhang.github.io/ubc-threejs/?view=orchard-door)，南侧另有一处 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=orchard)、[餐厅](https://zijiazhang.github.io/ubc-threejs/?view=orchard-dining)、[取餐区](https://zijiazhang.github.io/ubc-threejs/?view=orchard-servery)、[二层走廊](https://zijiazhang.github.io/ubc-threejs/?view=orchard-gallery) |
| Gateway 健康楼（Gateway Health Building） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=gateway-door)，另有东、西门 | [中庭](https://zijiazhang.github.io/ubc-threejs/?view=gateway)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=gateway-cafe)、[地下学习区](https://zijiazhang.github.io/ubc-threejs/?view=gateway-study) |
| 布坎南楼（Buchanan Building） | [Main Mall](https://zijiazhang.github.io/ubc-threejs/?view=buchanan-door)，另有庭院、连廊、咖啡馆和北侧的门 | [主街层大厅](https://zijiazhang.github.io/ubc-threejs/?view=buchanan)、[庭院层门厅](https://zijiazhang.github.io/ubc-threejs/?view=buchanan-lobby)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=buchanan-cafe) |
| Ponderosa 宿舍东楼（Ponderosa Commons East） | [北门](https://zijiazhang.github.io/ubc-threejs/?view=ponderosa-door) | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=ponderosa)、[展厅](https://zijiazhang.github.io/ubc-threejs/?view=ponderosa-gallery)、工作室走廊 |
| 施鲁姆楼（Gordon B. Shrum Building） | [北门](https://zijiazhang.github.io/ubc-threejs/?view=shrum-door)，另有东南门和西门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=shrum)、[地下学习区](https://zijiazhang.github.io/ubc-threejs/?view=shrum-commons)、[教室](https://zijiazhang.github.io/ubc-threejs/?view=shrum-classroom) |
| 安格斯楼（Henry Angus Building，商学院） | [Main Mall 南侧的门](https://zijiazhang.github.io/ubc-threejs/?view=angus-door)，另有北侧和咖啡馆的门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=angus)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=angus-cafe)、[中庭](https://zijiazhang.github.io/ubc-threejs/?view=angus-atrium)、[本科生中心](https://zijiazhang.github.io/ubc-threejs/?view=angus-centre) |
| 药学楼（Pharmaceutical Sciences Building） | [西门](https://zijiazhang.github.io/ubc-threejs/?view=pharmacy-door)，另有东门和南门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=pharmacy)、[走廊](https://zijiazhang.github.io/ubc-threejs/?view=pharmacy-concourse)、[阶梯教室](https://zijiazhang.github.io/ubc-threejs/?view=pharmacy-hall) |
| 生命科学中心（Life Sciences Centre） | [西南门](https://zijiazhang.github.io/ubc-threejs/?view=lifesci-door)，另有东南门和西门 | [西中庭](https://zijiazhang.github.io/ubc-threejs/?view=lifesci)、[走廊](https://zijiazhang.github.io/ubc-threejs/?view=lifesci-hall)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=lifesci-cafe) |
| 斯卡夫教学楼（Neville Scarfe Building） | [Main Mall](https://zijiazhang.github.io/ubc-threejs/?view=scarfe-door)，另有北侧和庭院的门 | [长廊](https://zijiazhang.github.io/ubc-threejs/?view=scarfe-hall)、[门厅](https://zijiazhang.github.io/ubc-threejs/?view=scarfe-entrance)、[图书馆门前](https://zijiazhang.github.io/ubc-threejs/?view=scarfe-library)，隔着玻璃看图书馆和咖啡馆 |
| 计算机科学楼（ICICS/Computer Science） | [Main Mall](https://zijiazhang.github.io/ubc-threejs/?view=iccs-door)，另有内院和东侧共三处门 | [中庭](https://zijiazhang.github.io/ubc-threejs/?view=iccs)、[休息区](https://zijiazhang.github.io/ubc-threejs/?view=iccs-lounge)、[玻璃走廊](https://zijiazhang.github.io/ubc-threejs/?view=iccs-corridor)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=iccs-cafe)、学习中心 |
| 贝尔金美术馆（Morris and Helen Belkin Art Gallery） | [Main Mall](https://zijiazhang.github.io/ubc-threejs/?view=belkin-door) | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=belkin)、[展厅](https://zijiazhang.github.io/ubc-threejs/?view=belkin-gallery)、[南展厅](https://zijiazhang.github.io/ubc-threejs/?view=belkin-south) |
| 学生生活楼（UBC Life Building） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=life-door)，另有北门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=life)、[南门厅](https://zijiazhang.github.io/ubc-threejs/?view=life-lobby) |
| 拉塞尔楼（Frederic Lasserre Building，建筑学院） | [北门](https://zijiazhang.github.io/ubc-threejs/?view=lasserre-door)，另有东门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=lasserre)、[走廊](https://zijiazhang.github.io/ubc-threejs/?view=lasserre-corridor) |
| 麦克劳德楼（Hector J. MacLeod Building） | [Main Mall](https://zijiazhang.github.io/ubc-threejs/?view=macleod-door)，另有南门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=macleod)、[走廊](https://zijiazhang.github.io/ubc-threejs/?view=macleod-corridor)、[自习区](https://zijiazhang.github.io/ubc-threejs/?view=macleod-study)、通往二层的楼梯 |
| 布罗克楼（Brock Hall） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=brock-door)，另有北门 | [中庭](https://zijiazhang.github.io/ubc-threejs/?view=brock)、[北厅](https://zijiazhang.github.io/ubc-threejs/?view=brock-north)、[南厅](https://zijiazhang.github.io/ubc-threejs/?view=brock-south) |
| 学生康体中心（Student Recreation Centre） | [北门](https://zijiazhang.github.io/ubc-threejs/?view=recreation-door)，另有西门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=recreation)、[前台](https://zijiazhang.github.io/ubc-threejs/?view=recreation-desk)、[二层球馆](https://zijiazhang.github.io/ubc-threejs/?view=recreation-gym) |
| 弗雷德里克·伍德剧院（Frederic Wood Theatre） | [东门](https://zijiazhang.github.io/ubc-threejs/?view=theatre-door)，另有南门和北门 | [门厅](https://zijiazhang.github.io/ubc-threejs/?view=theatre)、[门厅北端](https://zijiazhang.github.io/ubc-threejs/?view=theatre-north)、[下层门厅](https://zijiazhang.github.io/ubc-threejs/?view=theatre-lower) |
| 生物科学楼（Biological Sciences Building） | [西侧庭院的门](https://zijiazhang.github.io/ubc-threejs/?view=biology-door)，另有东门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=biology)、[阶梯教室](https://zijiazhang.github.io/ubc-threejs/?view=biology-hall)、[学习区](https://zijiazhang.github.io/ubc-threejs/?view=biology-study) |
| 水生生态系统研究实验室（AERL） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=aerl-door)，共两处 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=aerl-lobby)、[中庭](https://zijiazhang.github.io/ubc-threejs/?view=aerl-atrium)、[阶梯教室](https://zijiazhang.github.io/ubc-threejs/?view=aerl-hall)、中庭楼梯通往的平台 |
| 亚洲中心（Asian Centre） | [West Mall](https://zijiazhang.github.io/ubc-threejs/?view=asian-door) | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=asian)、[图书馆](https://zijiazhang.github.io/ubc-threejs/?view=asian-library)、[礼堂](https://zijiazhang.github.io/ubc-threejs/?view=asian-auditorium) |
| 蔡章阁楼（C.K. Choi Building） | [West Mall](https://zijiazhang.github.io/ubc-threejs/?view=choi-door) | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=choi)、[休息厅](https://zijiazhang.github.io/ubc-threejs/?view=choi-lounge)、[会议室](https://zijiazhang.github.io/ubc-threejs/?view=choi-conference) |
| Liu 全球议题研究所（Liu Institute for Global Issues） | [北侧庭院的门](https://zijiazhang.github.io/ubc-threejs/?view=liu-door)，另有南侧庭院和 West Mall 的门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=liu)、[多树之厅](https://zijiazhang.github.io/ubc-threejs/?view=liu-trees)、[圆形讨论室](https://zijiazhang.github.io/ubc-threejs/?view=liu-case) |
| 科纳大学中心（Leon and Thea Koerner University Centre） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=ucen-door)，门廊两侧各一处 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=ucen)、[西侧餐厅](https://zijiazhang.github.io/ubc-threejs/?view=ucen-dining)、[吧台](https://zijiazhang.github.io/ubc-threejs/?view=ucen-bar) |
| 迈克尔·史密斯实验室（Michael Smith Laboratories） | [East Mall](https://zijiazhang.github.io/ubc-threejs/?view=msl-door) | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=msl)、[阶梯教室](https://zijiazhang.github.io/ubc-threejs/?view=msl-theatre)、[二层中庭](https://zijiazhang.github.io/ubc-threejs/?view=msl-atrium)、通往三层的旋转楼梯 |
| 麦克米伦楼（H.R. MacMillan Building） | [东侧庭院的门](https://zijiazhang.github.io/ubc-threejs/?view=macmillan-door)，另有西侧咖啡馆的门 | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=macmillan)、[160 教室](https://zijiazhang.github.io/ubc-threejs/?view=macmillan-class)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=macmillan-cafe) |
| 化学与生物工程楼（Chemical and Biological Engineering Building） | [南门](https://zijiazhang.github.io/ubc-threejs/?view=chbe-door)，另有东、西门 | [中庭](https://zijiazhang.github.io/ubc-threejs/?view=chbe)、[南门厅](https://zijiazhang.github.io/ubc-threejs/?view=chbe-lobby)、[二层休息区](https://zijiazhang.github.io/ubc-threejs/?view=chbe-lounge) |
| 韦斯布鲁克社区中心（Wesbrook Community Centre） | [东门](https://zijiazhang.github.io/ubc-threejs/?view=wesbrook-door) | [大厅](https://zijiazhang.github.io/ubc-threejs/?view=wesbrook)、[咖啡馆](https://zijiazhang.github.io/ubc-threejs/?view=wesbrook-cafe)、[体育馆](https://zijiazhang.github.io/ubc-threejs/?view=wesbrook-gym)、[二层走廊](https://zijiazhang.github.io/ubc-threejs/?view=wesbrook-gallery) |

室内随距离加载和释放，未加载时外墙仍显示原来的窗户和关着的门。布局参考公开的平面图、开发申请图纸和照片，来源没有写明的部分按 UBC 常见做法补全，逐栋注明在 ubc-blender 的 `Scripts/GroundPlans/<代号>.py` 开头。照片、海报和招贴都是自制图形，没有复制原作或商标。地球科学楼靠东侧和南侧玻璃的位置误差可达 3 米，测试大厅的实际地面约低 4 米，这里按室外地面高度表示。

室内模型由 ubc-blender 的 `GroundRooms.py` 生成：`bash Scripts/GroundPlans/build.sh <代号>` 打开外墙、建模并检查走动，做法写在 `Scripts/GroundPlans/README.md`。再用 `tools/campus/export_rooms.py --code <代号>` 导出到 `public/rooms/`，每栋 5 至 15 分钟，`--out` 可导出到别的文件夹试看。天光、反弹光和灯光已预先计算，直射阳光与阴影仍为实时。`node tools/rooms-walk-test.mjs` 检查每扇门都能进出、不会把人关在里面，再从门口走到每个空间。新增一栋楼时，在这个脚本开头的 `closed` 里加一行，写明哪些空间本来就进不去。后面加上目录和代号就只检查这几栋：`node tools/rooms-walk-test.mjs public/rooms ALRD ORCH`。`node tools/room-check.mjs <代号>` 在导出前检查单栋，并记下人能站到哪些位置（`stand.json`）。导出时据此判断薄墙和天花板哪一面朝向访客，所以改过模型后要先运行它，`build.sh` 已包含这一步。

校园地形会从楼底下穿过。低于地形的地面由 `tools/campus/open_ground.py` 处理：它读取 `src/rooms.json` 里每栋楼的轮廓，写入 `src/open-ground.json`，网页加载地形时由 `src/open-ground.js` 沿轮廓切开。被切的三角面仍留在原来的光照图块里，全校光照不必重新烘焙。下载地形时先显示的 8 米粗网格也照样切开。同一工具还收起室内的花园矮墙，去掉长在室内的灌木和草花，以及枝叶会穿墙进屋的植物，并把树冠伸进室内的树挪开。它以一个已提交的版本为起点（`--base`），该版本里已经打开的楼原样保留，只处理新加的楼，所以地面图块换新后可以再跑一遍。`--check` 只报告差别，不写文件。

白天和傍晚的室内灯按真实照度计算：地面约 400 勒克斯，与室外阳光的比例和现实一致。自动曝光照虚幻引擎 5 的做法：整幅画面只乘一个倍率，不再逐个像素提亮，所以画面里的明暗之比保持不变。室内和室外用同一套算法，只看画面里有多亮、光是什么颜色，不看人站在哪里。测光在画面里均匀取 480 个点，中间偏下的权重大一些，把对数亮度分进 64 格直方图，去掉最暗和最亮的各一成再取平均。倍率由补偿曲线决定：画面每暗一档只补回 0.45 档，所以树荫比阳光下暗，傍晚比中午暗；从房间那样的暗处起几乎全部补回，白天的室内仍比室外暗，但里面的东西都看得见。只有远比晒到太阳的墙还亮的地方（傍晚的天空、从室内看出去的窗外）会压低一些，颜色不会发白。在房间里，光线的颜色也抵消一部分，让白墙看起来是白的；室外傍晚的光保持暖色。画面变化的快慢按每秒多少档计算：由暗到亮每秒 2.4 档，由亮到暗每秒 1.2 档，相差不到 1.5 档时逐渐放慢，所以转头时不明显，刚到一个地点的头一两秒最快。没有自动曝光的画面设置（例如手机的流畅画质）和原版 WebGL 的手机画面每半秒读回几行像素来判断。走进房间的第一眼先用估计值：`Outlook.bin` 记下每隔 1.5 米站着时各个方向有多少是窗外（`tools/campus/room_outlook.py`），颜色取自室内全景图。曝光越高，亮处的光晕越弱，否则一张晒到太阳的桌子会让整个画面蒙上白雾。夜间室外没有按真实比例变暗，所以夜间灯光仍按观感设定。Beaty 博物馆也沿用原来的灯光和曝光。参数在 `src/eyes.js` 和 `src/rooms.js`。

平整的墙、地面、天花板和桌面从光照页读取烘焙光照，细小和弯曲的物件把光照存在顶点上。两者都按时段分开存放，只下载当前时段。切换时段时先在后台准备好新的一份，再在同一帧换上。下载失败时保留原来的光照，十秒后重试。隔壁楼和「小」纹理使用一半尺寸的光照页。文件格式和烘焙步骤见 [tools/campus/README.md](tools/campus/README.md#楼内首层的光照)。

墙面、地面和木材来自 Poly Haven 扫描和程序生成的细节，由 `tools/campus/room_skins.py` 合成所有楼共用的贴图：`public/rooms/skins.webp` 是混凝土、抛光地面和木纹，`skins-fine.webp` 是石膏板、织物、地毯、磨损和石子，共约 2 MB，名称带 `-s` 的是「小」纹理用的小图，共 0.4 MB。每种材质的尺寸、接缝、污渍、划痕和墙脚积灰写在 `src/room-skins.js`，按名称与 ubc-blender 的 `RoomKit.py` 里的 `KINDS` 对应，顺序可以不同。在 `KINDS` 里新增材质时，也要在 `src/room-skins.js` 加上同名的一行，否则用到它的那栋楼不会显示室内。最多 32 种。

立着的木格栅（`laths`、`battens`、`palings`）只有一个平面，条与条之间的缝和缝里的暗处由着色器画出，远处换成平均亮度。做成实体时，隔一间屋子看过去会出现摩尔纹。`brick` 与校园外墙的砖同一尺寸和砌法，用来补外墙被切开的地方。`KINDS` 里还没有的材质由用到它的 `GroundPlans/<代号>.py` 自己登记。

磨损的位置在加载时由 `src/room-traces.js` 算出，不占下载量：从各个门到座位的最短路线上地面磨得更旧，门扇和门边有手印，椅背高度有刮痕，木构件的棱边褪漆。

选用实时倒影时，脚下的光滑地面由 `src/room-mirror.js` 把室内再画一遍，离地越高越模糊，手机上也一样。其他反光的表面和预制倒影使用 `Views.bin` 里各空间的全景图。位置在所有空间的范围之外时（壁龛、楼梯），用最近的空间，它的墙按距离往后退。

手机的建筑投影用远景的简化外壳，窗户是实心的，所以能进的楼另有一份 `Shade.bin`：`tools/campus/room_casters.py` 从室内朝三个时段的太阳反向追踪，挑出真正挡光的窗框、楼板和家具。人在室内时，手机把投影范围收到 100 米内，窗格影子才看得清。只改投影时给 `export_rooms.py` 加 `--shade`，约 40 秒，不必重新烘焙。每次重新导出后，把 `src/assets.js` 里 `roomFile` 的版本号加一，否则浏览器缓存可能把新索引和旧文件混用。

434 栋楼的远景外壳由 `tools/lod/buildings.mjs` 从近景精模算出，其中 131 栋用手工制作的网格，每栋一行设置写在 `tools/lod/buildings.json`，用法见 `tools/lod/buildings.md`。手机投影时，这些外壳沿光线方向后移 0.3 米，免得把阴影投在它们所代表的近景墙面上。

## 海滩

校园西面和北面的海岸从 Wreck Beach 一直铺到 Spanish Banks，包括沙滩、砾石、浅海、海崖、坡上的树林、漂木、六条下坡小径、防波堤、丁坝、两座探照灯塔和岸边设施。树林在 760 米以内开始下载，沙滩上的东西在 300 米以内开始下载。地址加 `?shore=off` 会回到原来的粗略海岸，网页也不请求 `public/shore/` 里的任何文件。

| 文件 | 内容 |
| --- | --- |
| `src/shore-world.js` | 总开关。读取 `public/shore/index.json`，建立各模块，转发每帧更新、时段和行走判断。某个模块或文件失败时只写一条警告，其余照常 |
| `src/shore-ground.js`、`src/shore.js` | 地面与海水 |
| `src/shore-things.js`、`src/shore-built.js`、`src/shore-woods.js` | 漂木与石块、人造物、树林与林下植物 |
| `src/shore-skins.js`、`src/gpu-shore-skins.js` | 材质，分别供 WebGL 原版和 TSL 渲染器使用 |
| `src/shore-codec.js`、`tools/shore/load/codec.py` | 网格 SHM1、摆放行 SHI1、行走行 SHW1 的读写。两边必须一起改，`codec.py <文件夹>` 写出样本后用 `codec-test.mjs <文件夹>` 核对 |
| `src/shore-walk.js` | 立柱、原木、方块和坡道四种行走形状。台阶是坡道，所以上下楼梯不会一级一级地跳。膝盖以下的细漂木可以跨过去 |

地面按 128 米方格存放。旧地形里被海滩取代的三角面逐个登记在 `ground/faces.json`，下载地形时收成一点，编号不变，全校光照不必重新烘焙。新地面没有下载完时，旧地面一直留着，不会出现空洞。`faces.json` 记有每个旧地形文件的校验值，重新导出校园地形之后要重跑地面工具，`verify.mjs` 会指出哪些文件对不上。

各部分的生成工具在 `tools/shore/`（`ground`、`skins`、`things`、`built`、`woods`、`load`），光照由 `tools/shore/ground/trace.py` 追踪。改动任何文件后依次运行

```sh
python tools/shore/load/merge.py                 # 合并清单，写入大小和校验值
node tools/shore/load/verify.mjs public          # 清单、预算、网格、摆放行、行走行、旧地形校验
npm run build
node tools/shore/load/walk.mjs                   # 用网页自身的行走代码上下每条小径
node tools/shore/load/phone.mjs                  # 手机档在各海滩和三个时段的三角形与缓冲
node tools/shore/load/off.mjs                    # ?shore=off 时没有请求。BEFORE=<旧版 dist> 可逐像素比较
node tools/shore/load/break.mjs                  # 逐个拿掉文件，漫步仍要能继续
node tools/shore/load/menu.mjs public/menu       # 四个海滩起点的菜单图片
```

海浪声来自离水边最近的一点，在 `sound.js` 里合成，没有录音文件。

`coast.json` 是地图和海浪声用的海岸线和沙滩轮廓，由 `coast.py` 从高程生成。Blender 里的模型是 `UBC_Campus/Blender/Modules/Shore*.blend`，用 `tools/shore/load/InstallShore.py` 装进校园文件，步骤写在它的开头。

海岸和树高来自 CanElevation 公开激光测量，小径、台阶和丁坝的走向部分参考 OpenStreetMap。漂木、石块和坡上的树由程序摆放，不对应现场的某一根或某一棵。灯塔上的壁画为自制图案。

## 外围街区

校园北面和东面的住宅区、University Boulevard 的店铺和村子、Wesbrook Mall 的灌木坡都是另一套数据，放在 `public/outer/`。房屋的位置、尺寸、檐高和屋顶形式来自公开激光测量，树篱和庭院树也是。房屋的样子由程序从十种类型中生成，不对应任何一户真实的住家，车牌、门牌和店名一律没有。地址加 `?outer=off` 会回到原来的外围，网页也不请求 `public/outer/` 里的任何文件。

| 文件 | 内容 |
| --- | --- |
| `src/outer.js` | 总开关。读取 `public/outer/index.json`，建立各模块。某个模块或文件失败时只写一条警告，其余照常 |
| `src/outer-tiles.js`、`src/outer-codec.js` | 房屋、店铺、树篱、院墙、路沿和车道的网格。近处每 64 米一块，远处每 256 米一块，近块出现时远块让出位置，不会画两遍 |
| `src/outer-skins.js`、`src/outer-leaf.js` 和同名的 `gpu-*` | 墙板、砖石、屋瓦、玻璃和树篱的材质，分别供 WebGL 原版和 TSL 渲染器使用。没有新增贴图 |
| `src/outer-props.js`、`src/outer-woods.js`、`src/outer-ground.js` | 路灯和消防栓等小物件、树木、草坪与地面的遮暗 |
| `src/outer-walk.js` | 房屋轮廓、树篱、院墙和台阶的行走判断。轮廓和 `places.json` 一起下载，第一次落脚之前就已生效 |
| `src/street-light.js` | 街上的路灯和校园的路灯一样实时照亮所有东西。`public/outer/lamps.bin` 存有每盏灯的位置和它投下的阴影 |

各部分的生成工具在 `tools/outer/`（`homes`、`village`、`edges`、`ground`、`woods`、`load`），每栋房屋或每段树篱写成一个 `<部分>/<编号>.npz`，格式见 `tools/outer/load/outer_codec.py`。之后依次运行

```sh
python tools/outer/load/light.py --snap <文件夹> --out <文件夹>    # 追踪天光、反光和窗光；大墙面在光线转折处自动加点；路灯阴影；地面遮暗
python tools/outer/load/pack.py --parts <文件夹>/fine --light <文件夹>/light.npz --tight   # 写入 public/outer/tiles、walk.bin、index.json
python tools/outer/village/lanterns.py           # 村区街道的路灯写进路边物件清单，在 edges/things.py 之前运行一次
python tools/outer/edges/parked.py <图片>         # 沿路边停放的车和公交候车亭，在 layout.py、lanterns.py 和地面平面图之后，edges/build.py 之前
python tools/outer/edges/touch.py                # 之后运行：错开相邻同款的车，小巷里的车，撤掉街上没有的灌木。可以重复运行
python tools/outer/edges/furniture.py            # 大街上的灯杆、架空线、信号灯和木电杆，写进路边物件清单，在 edges/things.py 之前。可以重复运行
python tools/outer/ground/highways.py            # 干道的标线和路沿；NW Marine Drive 贴着海滩地面铺（shore_soup.mjs 读取），海滩地面改动后先删掉缓存 shoreside.f32、shoreland.f32
python tools/outer/ground/clear.py               # 地面平面图改动后更新不长草的范围 ground/clear.bin，在 pack.py --index 之前
python tools/outer/woods/files.py old            # 海滩的 woods/models.bin 改动后重新找出没有枝条相连的针叶（loose.py）
python tools/outer/load/pack.py --index          # 其他文件改动后只更新清单
node tools/outer/load/verify.mjs public          # 清单、预算（整个 public/outer 不超过 16.5 MB）、每个网格、轮廓、行走行
python tools/outer/load/solid_test.py            # 沿所有道路和小径走一遍，不能被挡住，院子里不能出不来
python tools/outer/load/phone_load.py            # 手机在地图上每隔 8 米、16 个方向各画多少三角形，上限 81,000；--thin 从路边撤掉放不下的车
npm run build
node tools/outer/load/walk.mjs lines random links                  # 用网页自身的行走代码再走一遍，并打开旧链接
node tools/outer/load/page.mjs spots             # 各地点的三角形、绘制次数和显存。另有 off、break、links、time
```

`light.py` 需要 `embreex` 和校园的原始网格，做法与校园光照相同。追踪时不含校园原有的路灯和街上的路灯，它们在夜里实时照明；门灯和亮着的窗户则写在网格的光照表里。改动草坪颜色后，要把新颜色写进 `trace.py` 的 `LAWN` 再追踪一次，浅色墙面的反光随它变化。

Blender 里的模型是 `UBC_Campus/Blender/Modules/Outer*.blend`，由 `tools/outer/load/OuterCommon.py` 从同一批 `npz` 生成，手工修改可以写回，再用 `InstallOuter.py` 装进校园文件。

停在路边的车有 223 辆，车头顺着行车方向，让开车道口、路口、消防栓和停车标志；店铺后面的小巷里另有 2 辆。每条街停多少辆、减速带和候车亭放在哪里是按街景目测估计的，不是测量结果。University Boulevard 上带吊灯和架空线的钢杆、W 16th Avenue 和 SW Marine Drive 的灰色弯臂灯杆、信号灯以及 Western Parkway 的木电杆也是这样摆的：样子照街景，位置按间距推算。

## 室外材质与倒影

[查看路沿](https://zijiazhang.github.io/ubc-threejs/?view=verge&quality=high)时，可以沿草坪边缘走动，观察路侧高差、窄带露土和不规则的草簇。网页和 Blender 共用铺砖磨损贴图，按位置调节边角破损、粗糙度、污渍和细裂纹。石材的缺损由材质表现，不影响通行。

精细画质可在主菜单「Graphics」面板的「倒影方式」（Reflections）中选「预制」或「实时」。玻璃和喷泉水面共用这一选择，两者都可在「细节与光影」中分别开关。开始漫步时保存设置。手机和平板默认预制，电脑默认实时，都可以改选。可通过 [巴克喷泉预制倒影](https://zijiazhang.github.io/ubc-threejs/?menu=1&place=1&quality=high&reflection=baked) 或 [实时倒影](https://zijiazhang.github.io/ubc-threejs/?menu=1&place=1&quality=high&reflection=live) 进入菜单。

预制玻璃反射按实际墙面采样。[在 Beaty 博物馆窗外查看](https://zijiazhang.github.io/ubc-threejs/?view=beaty-window&quality=high&reflection=baked&debug=1)。408 栋含玻璃的建筑共分成 15,125 段。共面的相邻窗户共用一次采样，连续长墙每段最多 26 米，边缘混合相邻倒影。日间、傍晚和夜晚各有一套 WebP 小图。每段从固定位置采样，转向时实时计算反射方向，沿墙走动的近景视差为近似值。室外树木使用简化模型。

视野内的近处玻璃按面积、朝向和距离排序，优先载入最多 24 段，显存固定为 3 MiB。iOS 最多缓存两张解码后的 512 × 256 分页，转动时暂缓更新。远处、未加载或加载失败的玻璃使用原来的 22 处区域全景。喷泉继续使用独立的 1024 × 512 全景，波纹和反射方向实时计算。

更新场景后，依次执行 `node tools/glass-walls.mjs`、`node tools/wall-structures.mjs`、`node tools/wall-landscape.mjs` 和 `python tools/bake-walls.py`。Python 需要 numpy、Pillow、scipy 和 embreex。临时网格和未压缩像素存放在 `test-results/walls`。区域和喷泉全景分别用 `node tools/bake-reflections.mjs` 和 `node tools/bake-fountain.mjs` 生成。构建后运行 `npm run test:walls`，可以验证三个时段的贴图是否影响画面，以及 WebGL 原版降到流畅档后是否释放贴图。

关着的窗后是一间按视线推算的房间，没有几何体，也不占贴图：白天室内较暗，有的挂窗帘，七种房间中有三种装百叶帘，落地玻璃门除外。傍晚每四扇窗亮一盏灯，靠近天花板处较亮。没有预制倒影的窗户映出天空和 24 米外的一排树，亮度设有上限，夕阳下整面墙的玻璃不会发白。两套渲染器分别由 `src/gpu-architecture.js`、`src/gpu-reflections.js` 和 `src/buildings.js` 绘制，修改时须保持一致。

外墙的雨痕、潮湿色块和墙脚溅污取自铺砖磨损图的泥土通道，没有新增贴图；50 米外雨痕渐隐，浅色漆面较干净，外圈住宅不受影响。墙脚高度来自光照场，见 `src/gpu-field.js` 和 `src/irradiance.js`。Vanier 十二栋宿舍的砖层已经建模，着色器只补竖缝和逐块色差，层高与起点记在 `src/window-finishes.json` 的 `courses`，重新导出模型后须重新测量。模型自带的道路、步道和踏步按颜色与朝向识别，使用铺砖的磨损效果，见 `src/paver-finish.js` 的 `isPoured`。

实时模式用镜像相机绘制喷泉水面倒影，玻璃则保留两张环境反射图。后台拍完六面，生成完整的纹理层级后才将新倒影混入画面，通常用时约 0.42 秒。iOS 上首次绘制和快速转向时会暂缓更新。

## 混合光照

网页只使用混合光照。太阳阴影跟随相机实时更新，夜间按表面朝向与距离计算附近路灯的照明。日间、傍晚、夜晚分别烘焙间接光。按 **B** 可以在同一视角开关间接光。

#### 远处的太阳阴影

太阳在日间和傍晚两档里各自不动，所以实时阴影范围以外的阴影可以预先算好。`tools/campus/sun_far.py` 从太阳的方向看整个校园，每个格子代表一束阳光，记下它在海拔多高处被挡住（8 位，每级半米），比这更低的地方就在阴影里。投影的有建筑、街具、主林荫道橡树的树叶、其余树木的简化树冠和地形的背阳坡；外围森林和海滩上的东西没有算入。电脑用的图日间 6144×3072、傍晚 6144×2048，手机每边减半，四个文件共约 4.7 MB，在 `public/finishes/sun-far/`，第一个画面之后才载入。`src/gpu-sun-far.js` 把它作为缓冲区读取，因为有些材质已经用满 16 张贴图。关掉实时阴影时，它从脚下开始生效。WebGL 2 和原来的渲染器没有这一项。建筑、树木或地形改动后要重新运行：

```bash
python tools/campus/sun_far.py --scene <bake15_scene.py 生成的场景文件夹> --ground <同一次生成的 shown.f32> --work <临时文件夹>
```

全校间接光探针的间距为 1.7 × 1.9 米。Main Mall 沿线 307.2 × 1,432 米的区域另有两层地面光照。脚边每像素 5 厘米，中远处及分块加载期间每像素 16 厘米。精细层按位置加载，三个时段与共享天空遮挡共 28.8 MB。桌面端从 29 至 47 米平滑过渡到中距离层，移动端从 7 至 15 米过渡。

[全校表面光照](https://github.com/ZijiaZhang/ubc-lightmaps)按位置加载网格的独立 UV、当前时段的 WebP 和共享的天空遮挡。目标间距 5 厘米。相邻的光照页合并成最大 1 MiB 的分包。等待下载或网络失败时，继续使用原有探针和局部光照。

iPhone 和 iPad 只读取附近的光照索引。每块覆盖 256 米见方的区域，四边各多含 48 米，保留边界附近的光照页。更新全校索引后，用 Node 24 运行 `node tools/pack-ios-atlas.mjs ../ubc-lightmaps/v2/index.bin`，将生成的 `public/finishes/ios-atlas/` 和 `src/ios-atlas-cells.js` 一起发布。桌面端继续读取光照仓库的完整索引。

iOS 上，光照坐标使用每顶点 6 字节，保留原模型索引。需要拆分顶点的接缝和部分相邻三角形沿用基础间接光。WebGL 下转动时暂缓处理新的坐标和光照页，WebGPU 照常加载。调试信息显示已载入的光照页数、预制贴图的加载状态或实时反射的累计绘制次数。构建后运行 `npm run test:ios-webp` 和 `npm run test:reflections` 可检查巴克喷泉的开关组合与倒影切换。

抬高的物体使用实际表面位置查询间接光。钟楼花园的 43 块台阶石面与 36 块座板另有按面展开的 5 厘米试验图集，走近时只请求共享天空和当前时段，离开后释放。详见[压缩测试与全校容量估算](docs/lighting-compression.md)。

[钟楼台阶](https://zijiazhang.github.io/ubc-threejs/?view=ladner-steps&light=gold) · [花园长椅](https://zijiazhang.github.io/ubc-threejs/?view=ladner-seat&light=gold) · [IKB 铺砖](https://zijiazhang.github.io/ubc-threejs/?view=ikb-pavers&light=sun) · [西门灯柱](https://zijiazhang.github.io/ubc-threejs/?view=ikb-lamp&light=night)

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
| 环顾 | 单击画面后移动鼠标（Esc 松开），或拖动鼠标 |
| 打开地图 | M |
| 切换时段、开启声音 | 右上角的太阳和扬声器按钮 |
| 开关烘焙间接光 | B |
| 切换界面、全屏、性能统计 | H、F、P |

触屏上，左侧滑动行走，右侧拖动环顾。点击左下角的地图可以选择目的地。

## 画面设置

主菜单右上角的「Graphics」一行写着当前的画质和渲染尺寸，例如「Suggested · 1800 × 1125」，点一下打开全部画面设置。窗口够宽时面板从右侧滑出，旁边的地点、时段和「开始漫步」照常可用。竖屏时面板从下方升起，点「Done」、点面板以外或按 Esc 收起。原有的选项都在，分成五组：

- 预设（Preset）：Low、Medium、High。原版 WebGL 在这里选流畅或精细画质。
- 清晰度（Sharpness）：渲染分辨率、像素上限、抗锯齿、纹理。
- 距离（Distance）：视距、模型距离、LOD 及其距离表。
- 光影（Light）：阴影精度、倒影方式、「细节与光影」。
- 系统（System）：渲染器、调试信息、上次调试记录。

什么都没改时那一行写「Suggested」，选了预设写它的名字，改过别的写「Custom」，原版 WebGL 写 Quality 或 Performance。面板顶部显示实际的渲染尺寸和抗锯齿模式。手机和平板上，设置高于本机建议值时那一行变成琥珀色，完整的提示在面板底部。

漫步中，右上角「漫步设置」可以实时调整画面，也可以返回主菜单更换地点或时段。选择「继续漫步」会回到暂停的位置。浏览器会记住这些选择。

手机、平板和电脑的画质选项完全相同，只有「自动」的取值因设备而异，没有手机版或电脑版的总开关。

- **抗锯齿**可选关闭、FXAA、SMAA、TAA 或 TAA + SMAA。桌面的精细画质默认用 TAA 稳定行走时的树叶和细线，手机默认用 FXAA。流畅画质默认关闭抗锯齿，选择 TAA 或组合模式时会分别使用 FXAA 或 SMAA。桌面缺少浮点渲染支持时，手动开启抗锯齿会使用 FXAA。原版 WebGL 在手机上只有 FXAA 和 TAA，选了别的会在选项下方显示实际使用的模式。
- **渲染分辨率**可自动调整，也可按设备原生像素的 25% 到 200% 缩放。百分比同时作用于宽和高。实际尺寸受显卡和像素上限约束，生效的分辨率和抗锯齿模式显示在选项下方。
- **像素上限**（Pixel limit）是最多绘制多少像素，可选自动或 70 万到 830 万。自动时通常为 829 万，iPhone 和 iPad 约 66 万。安卓的自动分辨率和上限与桌面相同，需要更流畅时可手选较低的比例或上限。
- **阴影精度**（Shadow size）是每级阴影贴图的边长，可选自动或 512 到 4096 像素。它与分辨率互不影响，可以分别调低后对比。打开调试信息，开头几行会显示实际分辨率、抗锯齿、帧率和阴影精度。
- **模型距离**（Model distance）可选自动、近或远，决定建筑和树木在多远处换成简化模型，用于 WebGPU 和 WebGL 2。
- **纹理**（Textures）可选自动、小或全，只在主菜单的「Graphics」面板里，更改后重新载入。「小」是手机默认下载的图片和室内光照页，「全」是电脑默认的一套。
- 带 `?place=` 或 `?view=` 的直达链接会跳过菜单。可以用 `?aa=taa-smaa&scale=150` 预选参数。

### 手机和平板

安卓手机和平板与 iPhone、iPad 使用同一套自动设置和内存管理，下文除注明外都适用。安卓要求桌面版网页时也能识别，Chromebook 和触屏电脑仍按桌面处理。安卓只有渲染分辨率沿用桌面的规则。

| 选项的自动值 | 手机和平板 | 电脑 |
| --- | --- | --- |
| 抗锯齿（精细） | FXAA | TAA |
| 像素上限 | iPhone 和 iPad 约 66 万，安卓 829 万 | 829 万 |
| 阴影精度（WebGPU 和 WebGL 2） | 768 或 1536 | 2048 或 4096 |
| 模型距离 | 近 | 远 |
| 纹理 | 小 | 全 |
| 倒影 | 预制 | 实时 |

在手机上选得比自动值高时，选项下方会出现一行提示，不会阻止选择。电脑也可以选用手机的取值，例如[这个链接](https://zijiazhang.github.io/ubc-threejs/?menu=1&aa=fxaa&pixels=0.7&shadow=1536&reach=near&textures=small&reflection=baked)。

触屏默认使用流畅画质，自动抗锯齿关闭。精细档自动使用 FXAA，默认远景仍为 745 米。设备缺少浮点渲染支持时直接绘制到屏幕。FXAA 与色调映射共用一次输出，只分配一张场景缓冲，省去屏幕空间环境遮蔽、辉光和时域大气散射。原版 WebGL 的阴影自动为两级 1024 × 1024。精细档分帧更新阴影、玻璃和水面倒影，反射相机只绘制建筑、地形和远处树木。水面倒影尺寸为 384 × 192。

iOS 以每帧 400 万个三角形为目标，调试信息分别列出主画面、阴影和实时倒影。相机和太阳分别裁剪可见物体，影子会落进画面的建筑一律投影，不设三角形上限。远处的红橡用多角度树冠贴图替代，草坪优先保留脚边的草叶。密集建筑和实时倒影仍可能超出目标。构建后运行 `npm run test:ios-triangles` 可在 Wyman Plaza 和巴克喷泉测试旋转视角时的提交量。

首帧优先加载附近入口和碰撞面，等首帧绘制完成再补载可见建筑。砖边和小构件在脚边 3 米内常驻，远处精模按距离和朝向分配。红橡保留近景叶片几何，投影单独按距离简化。「小」纹理的叶片颜色与叶脉图各为 640 × 1024，远处植被用较小的多角度贴图。光照索引只保留一份分页记录。

三个时段复用同一套天空和光照纹理。近处的 WebP 图集在 WebGPU 下最多同时保留 32 页，两种 WebGL 下最多 4 页，逐张解码。手机使用 WebGPU 时，页面按预先算好的名单加载，名单列出每个 4 米方格能看到哪些页、各有多远，相邻方格和前进方向上的页也会提前加载。若近处还有缺页，精细光照会在缺页之前逐渐淡出，墙面和地面不会出现明暗硬边。下载失败的页沿用原来的混合光照，不影响其余页。换地点或时段后，精细光照从脚边向外亮起。桌面端和两种 WebGL 仍按距离挑选页面。单个网格超过 26 万顶点（WebGL 为 11 万），或新增光照坐标超过 20 MiB（WebGL 为 6 MiB）总预算时，继续使用原来的混合光照。WebGPU 和 WebGL 2 对照默认开启自动曝光，让黄昏的背阴处看得清楚，原版 WebGL 默认关闭，两边的开关分别保存。实时阴影和脚边的 5 厘米地面光照独立运行。

如果浏览器报告图形渲染中断且页面仍在，可点「用流畅画质回到原位」恢复站位、朝向和时段。此次恢复改用较低的设置，不会覆盖保存的偏好。

iOS 在内存不够时会直接关闭网页再重新打开，不通知网页。如果当时的设置高于建议值，再次打开时会先停在主菜单，说明上次漫步意外关闭，点「Use suggested settings」可把所有画质选项恢复为自动。直达链接也是如此。也可从[流畅画质入口](https://zijiazhang.github.io/ubc-threejs/?quality=low&aa=off&scale=auto&range=standard)重新开始。

下面几项只改做法、不改画面的提速办法从 2026 年 12 月 27 日起默认打开。链接加上 `?fast=0` 可以全部关掉来比较，例如[巴伯学习中心西门](https://zijiazhang.github.io/ubc-threejs/?view=barber-west&debug=1&fast=0)；下文写的 `?fast=1` 和「开关」指的就是这个默认状态。它们只对 WebGPU 和 WebGL 2 对照版起作用，打开时调试信息第一行末尾多出「· Fast」，从主菜单进入漫步、网页自行重新载入时都会保留。现在有四项：手机上先画实心的物体，最后画带镂空的树叶和灌木；手机使用预制倒影时，整块都在淡出起点以内的街道分块改用不含淡出判断的同一种材质；漫步途中新到的街道分块只有落进当前阴影图时才重画阴影；漫步途中新到的地形分块上的草分几小段种完，不挤在同一帧。

同一个开关现在还打开三组在电脑和模拟手机上量过的改动，实体手机尚未试过。省内存：网格和图片上传到显卡后不再留在脚本内存里，手机上是建筑、构件、地块、植物和房间的网格，以及天空全景和岸边的灰度图，电脑上还有地面的细节层；光照场只留显卡上的一份，电脑上表面光照图集也是；太阳的着色器编好后不再留着整套构建数据，WebGPU 下阴影图不带没人读取的颜色图；开着后期效果时，中间画面不带深度缓冲，WebGPU 下画布也不带；树林的格子只存一份。省每帧的处理器时间：相机和光照的数值每帧每种着色器只上传一次，不再每个物体各传一份；WebGPU 下每次绘制前的重复检查记住上一次的结果；电脑上光照页在后台线程里解码。缩短加载和加载画面消失后的卡顿：WebGPU 下阴影和后期效果的管线在加载画面后面一次并排建好，实时倒影立方体的管线在漫步的同时建好；电脑用 WebGPU 时图片在页面之外解码，上传后即释放；加载画面后面草地只种一次，邻近房间地面的磨损痕迹等首帧之后再算，开放底层处切割地面时只看够得着的开口。后台线程解码光照页、页面之外解码图片只在电脑上生效，实时倒影那一项只在选了实时倒影时生效，其余各项手机上都有。其中绘制前的检查、网格的释放、太阳的着色器和画布的深度缓冲依赖 three.js r187 的内部结构，版本对不上时自动退回原来的做法，并在控制台留下一行以「?fast=1:」开头的说明。

同一个开关还针对漫步途中内容到达时突然卡住的那一下加了五项做法。画面不变，只是新内容可能晚一点出现（等管线编译时电脑上每条 0.1 到 0.6 秒，手机上还不知道）；目标是内容到达的任何一帧里网页自己的工作不超过约 50 毫秒，这个目标还没有完全做到（见第一项末尾）。实体手机尚未试过；电脑上用模拟手机的 Chrome 开着开关站在学习中心 100 秒，每种情形只跑了一两次，机器上同时有别的任务（忙的时候同一个着色器要写两三倍的时间），数字仅供参考。从第 50 秒起转身环顾、处理器不放慢：超过 100 毫秒的帧，线上版本 9 帧共 4.9 秒，转身后的第一帧 2.2 秒；现在 3 帧共 0.6 到 0.7 秒，转身后的第一帧 0.11 到 0.13 秒，最长的一帧 0.38 到 0.46 秒是转向海岸时海岸地面的管线，那里还没有照第一项去做。同样的走法、处理器放慢 5 倍：17 帧共 3.3 秒，转身后的第一帧 0.28 秒，最长的 0.39 秒是进入漫步的第一帧。一，等着色器：新到的街道分块、地形分块、建筑和外围地图分块，如果它的材质配上它的顶点格式还没有着色器，先不进场景，由一个只有三个顶点、什么也画不出来的样品让 three.js 写好着色器，管线交给显卡在漫步的同时编译，编好后它才进来，在此之前它要替换的东西留在原处，最多等 4 秒，到时管线还在编译就接着等到编完，最多 12 秒（提前进来用的也是这条管线，编好之前 three.js 不画它，而它要替换的东西已经撤走）。在身后到达的内容也这样准备，不等转身看到它：否则它们的着色器和管线都挤在转身后的第一帧里（只准备视野内的内容时，那一帧不放慢 1.1 到 1.4 秒，放慢 5 倍 2.0 秒）。代价是一直站着不转身时，身后那几种内容的着色器也写出来，每种一次：不放慢时每个 8 到 40 毫秒，没有因此超过 100 毫秒的帧；放慢 5 倍时每个 0.15 到 0.33 秒（机器忙时到 0.47 秒），100 秒里多出 4 到 8 帧这样的帧，共 1 到 2.4 秒。只在 WebGPU 下、加载画面之外起作用；加载画面期间就进了场景、但不在视野里的内容还没有这样准备，转身后第一帧里剩下的就是它。three.js 写着色器本身仍然在一帧之内，在放慢 5 倍的电脑上街道材质要 50 到 110 毫秒，地面和外围建筑的材质要 200 到 300 毫秒，这一段还没有挪开。二，分段整理：街道分块和地形分块到达后的整理分成几段，两帧之间最多做约 4 毫秒，其余留到下一帧之后，每帧最多有一个新网格进场景（一个大的街道分块原来一口气整理完，电脑上 12 到 27 毫秒，估计手机上 35 到 135 毫秒）。三，短的阴影着色器：不透明的墙面和铺地画进阴影图时不再带上整套颜色计算，深度相同（three.js r187 为了读一个透明度把整面墙的颜色写进阴影着色器，2.6 万到 9.7 万个字符，现在不到 1000 个；模拟手机上每个这样的着色器原来要写 33 到 179 毫秒，现在 2 到 5 毫秒）。四，WebGPU 下法线和光照坐标上传前补齐到四字节，改用一次循环（原来每个顶点建一个小数组，大分块每个属性电脑上 6 到 10 毫秒，估计手机上 17 到 48 毫秒）。五，五分之一秒内到达的内容合在一起只重画一次阴影图。第三、四项依赖 three.js r187 的内部结构，版本对不上时自动退回原来的做法，并在控制台留下一行以「?fast=1:」开头的说明。

同一个开关在 WebGPU 下还把整个校园会用到的着色器全部提前备好，并且一直留着。原因是 iPhone：一条管线约要一秒，而且交给它「在一旁」编译时画面照样停住，所以漫步中每遇到一种新内容就卡一到几秒，等也没有用。做法有四步。一，留住：three.js 在最后一个用到它的物体离开时会扔掉管线，换时段时会把同一个着色器写成次序不同的文本而重新编译；现在做过的都留到离开页面为止，文本的次序也固定。二，清单：`src/shader-kinds.json` 列出校园里会出现的每一种内容，以及每种离各个起点最近有多远，由 `tools/shader-kinds.mjs` 从街道分块、建筑、植物、花坛、房间、海滩和外围地图的数据算出；每个制作内容的模块用 `src/kinds.js` 说明自己的内容长什么样，交出一个只有三个顶点、什么也画不出来的样品。三，加载画面里多一步「Preparing shaders」（`src/gpu-prepare.js`）：把清单上的样品和场景里已有的东西按离起点的远近分小批画出来，每批都经过漫步时会用到的每一遍绘制（主画面、阴影，选了实时倒影时还有倒影立方体、水池倒影和室内光滑地面的倒影），等管线真的编译好再画下一批，后期效果的管线在随后的「Compiling shaders」里做。每批大小按上一批的快慢调整，约 0.7 秒报一次「120 of 217 · about 40 s left」。更换抗锯齿时加载画面后面同样做一遍（主画面的格式变了，要另做一套）；换时段时管线只多两三条，但 three.js 会把每个着色器的文本重写一遍，也放在加载画面后面做，换时段因此多等几秒（否则换完时段一转身，一帧里要写二十来个）。四，漫步途中到达的内容仍然先过上一段说的那道门，清单漏掉的就照那里的办法做；房间和博物馆的材质是到了才建的，管线已经有了，但文本仍要写一遍，现在每帧只写一种。

同一个开关还让许多原来各写一份的着色器合用一份，要备的就少了：机主的手机设置从 184 条管线降到 121 条，电脑默认设置（实时倒影）从 352 条降到 215 条，着色器文本的总字数各少约三成（用脚本在 Node 里数的，不是在手机上量的）。做法有四项。一，只差几个数字的材质（各栋楼立面的不透明度，各种植物的染色、高度、宽度和透光，博物馆表面的金属度和光泽）把数字作为参数交给同一个着色器（`src/gpu-uniform.js` 的 `given`）；不加开关时这些数字仍是写死在着色器里的常数。二，阴影图只记深度，所以实心的东西合用一个不算颜色的阴影着色器，镂空的叶片只取图片的透明度（`src/gpu-shadow-plain.js`；材质用 `userData.plainShadow` 或 `userData.shadowAlpha` 声明自己属于哪一种）。三，房间里的金属件和其他表面合用一个着色器。四，海滩上没有图片的墙面用有图片的那一个，垫一张全零的小图。画面不变是逐条核对着色器文本得出的：进入算式的数字相同，算式也相同；没有做画面比较。清单也跟着从 84 行缩到 36 行，加载画面后面的样品在手机上从 239 个减到 217 个。以后给这些材质加新的差别时，优先写成参数，不要写成另一份着色器；在 `src/trees.js` 里改植物材质的做法时，要同时改 `tools/shader-kinds.mjs` 里的 `plantLook`。

同一个开关还让平时的漫步少做重复的事，只在 WebGPU 下。没有变化的模型照上一帧的记录直接画（`src/gpu-steady.js`）：每次先比较模型、位置、顶点数据、实例、材质的数值、光照、天空、贴图和画面目标，有一样不同就按 three.js 自己的办法画，每 32 帧也照样核对一次；换时间、改设置、改窗口大小时所有记录作废；室内材质每帧都有自己的倒影数值，从不照记录画。新到的东西离上次重画阴影图不到四分之一秒时，等到四分之一秒才进阴影，镜头走动或转动引起的重画不等。电脑上走过的建筑、街道分块、地面和草地先留在 `src/film-shelf.js` 里，最多 1.5 GB（浏览器报告的内存不到 8 GB 或者不报告时 400 MB），超出时先放掉最久没用的，回头走就不用重新下载；换时间、改设置时清空。建筑底层在电脑上多留 30 米才放掉。手机上什么也不多留。

代价是第一次加载变长：按 iPhone 每条管线一秒估算，手机约 110 到 120 条，大约两分钟；这是估算，实体手机上还没有试过。在一台快的电脑（i5-13600K、RTX 4090）的 Chrome 里用机主的手机设置试载，这一步 6 秒（合并着色器之前是 8 到 11 秒，两边都只试过一两次）；电脑默认设置要约 215 条，没有计时。漫步这一段没有在浏览器里量；用脚本在 Node 里装载网页自己的代码、换上一张只记录不画图的「显卡」核对过：机主的手机设置、手机默认设置和电脑默认设置（实时倒影）各走完 23 处，加载画面之后新做的管线都是 0 条。上限是连续 30 秒没有一条管线编译好，或者一共 8 分钟（只算网页在屏幕上的时间）：这不是预算，只防卡死，iPhone 上见过的最慢的一条约三秒，全部做完也用不到一半；到了上限就开始漫步，没做的照旧在漫步中做，控制台和调试信息里都写明还差几种。改动校园数据之后运行 `node tools/shader-kinds.mjs` 重写清单；发布时 `node tools/shader-kinds.mjs check` 会检查清单里有没有漏掉的种类，漏了就不发布。留住管线和固定次序依赖 three.js r187 的内部结构，版本对不上时自动退回原来的做法，并在控制台留下一行以「?fast=1:」开头的说明。

比较时用同一起点、时段和画质，开和不开各站一分钟，看调试信息里的 GPU、Frame 和帧率曲线。新加的几项主要应让 Update 和 Submit 变小，GPU 大致不变；三角形数和 Geometries 应当相同，Textures 会差几张。

## 本地运行

使用 Node.js 24，进入仓库目录后执行

```sh
npm ci
npm run dev
```

在浏览器中打开终端显示的本地地址。场景需要通过 HTTP 或 HTTPS 加载。

- `npm run build` 在 `dist/` 生成可部署到子目录的静态站点。
- `npm run preview` 在本地预览构建结果。
- `npm run test:cadence` 在巴克喷泉静止和转头时，检查每个前台动画回调是否都绘制一帧。默认在 Chrome 中模拟 iPhone，设置 `ENGINE=webkit` 可改用 WebKit，`PHONE=0` 可测桌面。实际帧率由浏览器、屏幕刷新率和设备负载决定。
- `npm test` 在构建后检查资源完整性及近远景玻璃分组，随后自动启动临时预览服务，用本机安装的 Chrome 进行漫游测试，截图写入 `test-results/`。
- `npm run test:features` 验证细节开关、资源请求、调试面板、上次记录与重新载入。设置 `ENGINE=webkit` 可用桌面 WebKit 测试 iPhone 渲染路径。

- `node tools/surface-test.mjs` 检查台阶、长椅、铺砖和入口灯四个机位，以及按时段加载的表面光照包。设置 `ENGINE=webkit` 可复查移动端。
- `npm run test:walk` 用网页自身的碰撞代码走台阶、平台、桥、贴墙路线和楼下的架空层。栏杆、花园墙和柱子必须挡住人，从地图落进围栏院子的访客必须能走出来。所有起始地点必须保持原位，空壳建筑必须关闭。
- `npm run test:museum` 验证步行进馆、折返坡道、上下楼层、玻璃反射过渡和卸载资源。支持 `ENGINE=webkit`。
- `npm run test:presets`、`npm run test:loading` 和 `npm run test:turn` 分别检查三档画质、进度统计和触屏转向。
- `python tools/campus/bake_sedgewick.py --verify-only` 在烘焙机上校验六块平台光照及两处原先被错误遮挡的铺砖。重新烘焙时，接收光照和投射阴影都读取修正后的分块网格。
- `npm run test:taa` 固定相机和风，检查八个采样位置与连续 16 帧的明暗变化，同时检测画面细节。
- `npm run test:ios` 使用桌面 Chrome 模拟 iPhone，检查连续触控转向、横竖屏切换、切换时段和强制中断后的恢复。另在 Main Mall、巴克喷泉、IKB 和 Beaty 停留并检查补载后的几何数据量，步行靠近喷泉复测铺装。设置 `ENGINE=webkit` 并安装 Playwright WebKit 后可用桌面 WebKit 复查转向、时段和地点切换。设备模拟无法复现系统内存限制。
- `node tools/ios-budget-test.mjs` 统计巴克喷泉精细档首次进入、停留、旋转和切换两档时的 WebGL 分配量。设置 `MENU=1` 从菜单选择喷泉和精细画质，设置 `MAX_GL_MIB` 可对所有阶段的峰值设上限。统计包含纹理、顶点和索引缓冲、渲染缓冲，另列场景几何的 CPU 数组。默认帧缓冲、驱动开销、图片解码和浏览器进程内存不在统计范围内。
- `npm run test:menu` 检查主菜单：九种窗口和手机尺寸下「开始漫步」不用滚动就在屏幕内；先请求所选起点的照片，再请求小图和相邻两张；「Graphics」面板在宽窗口靠右、竖屏从下方打开，选项齐全；小图、箭头、方向键和全部列表选的是同一个起点。然后进入漫步，检查时段选择、暂停和换地点。
- `npm run test:display` 检查分辨率、像素上限、抗锯齿、全屏、设置持久化，以及电脑使用手机的设置。
- `npm run test:android` 用桌面 Chrome 模拟安卓手机，检查设备识别、渲染像素数、阴影精度和三档预设，再检查两种设备的选项一致、手机使用电脑的设置和室内地面的实时倒影、手机上的提示和意外关闭后的主菜单，用 `RENDERER=webgpu` 或 `original` 可只测一种。
- `npm run test:textures` 分别在手机和电脑上选「小」「全」和自动纹理，检查下载的文件和画面，再从主菜单切换一次。用 `RENDERER=webgpu` 或 `original`、`DEVICE=phone` 或 `computer` 可只测一种。把 `BEFORE` 设为旧版构建的文件夹时，只核对自动纹理下载的文件是否与旧版相同。
- `npm run test:switch` 在漫步中更换抗锯齿：换的时候显示载入画面，备好后回到原处继续走，来回切换不留下多余的纹理。单独开关一种光影效果时不停下。
- `npm run test:exposure` 检查曝光曲线和变化的快慢，并从 Barber 中心的大厅走出西门，门内外同样的画面必须一样亮；还检查一堵晒到太阳的墙以下的明暗不被改变。
- `npm run test:curve` 检查调试信息里的平均帧率、最慢 1% 和 0.1% 的算法，并在漫步中确认这一行和曲线都显示出来。`BROWSER=0` 只跑算法部分。
- `npm run test:film` 不用浏览器。先检查演示影片的镜头轨道（一个镜头到底：慢行不超过跑步的速度，转动不急，依次看向学习中心和喷泉、钟楼、科纳图书馆的玻璃和 Main Mall，起飞处没有接缝，越过玫瑰园的平台和停车楼屋顶时它们在画面里都在 40 米以外）、影片点名的那片地砖在轨道上的位置和帧率统计，再用模拟的页面和加载器把影片从标题卡片到结果走一遍：卡片后面只等第一个画面、不去别处，镜头从不跳动也没有暗场，每一帧都计入、途中到达的东西在结果里写明，画面停住后影片最多快四分之一并按时结束（用 2026-12-25 那次手机录屏里的九次停顿重放），影片向加载提的几项要求按时提出、结束时收回，最后一个画面最多多停 5 秒，反射图按路段更换（包括一台模拟的手机），永远备不齐的第一个画面也不会一直等下去，中途结束、再播一遍和回到主菜单都走得通；挂住的传输会被放弃、只是排队的不会（用假的网络和缩短的时间）；最后把影片自己的文件和漫步里接它的那几个文件读一遍，确认用到的名字都有声明或导入（打包不会报这种错，`tools/free-names.mjs`）。它看不到画面。`node tools/film-rail-test.mjs --poses` 输出全部机位，`tools/film-clearance.py` 用地形测绘的数据核对这些机位离建筑、树冠、路灯和地面有多远。
- `npm run test:gpu-time` 检查三种渲染方式的 GPU 时间、浏览器不支持时的估算，以及关闭调试后不再计时。用 `RENDERER=webgpu`、`webgl2` 或 `original` 可只测一种。
- `npm run measure` 在空缓存的 Chrome 中测量首帧、原地停留、向前快走、转身及切换时段的累计资源量，保存截图和请求明细到 `test-results/stream/`。设置 `URL` 可以测试已部署的站点。

## 按位置加载

以 1440 × 860 桌面浏览器、默认 Main Mall 日间出生点为例，本地构建从开始到可以行走约需 50 MiB，此前约 192 MiB。这里按浏览器报告的资源响应体字节数统计。原地停留时，当前视野内的远处细节、投影以及周围的高清材质仍会继续下载。停留约 4 秒后的本地累计值约 114 MiB。实际用量取决于视角、路线、网络和缓存。

- 地形、街具、植被和三套烘焙光照分开索引。路灯数据只在进入夜晚时加载。移动每 8 米更新附近的资源，转身时优先加载新视野。地图跳转会优先准备目的地的碰撞和地面数据。
- 透光叶片、法线和脚下的地面使用原始贴图。远处表面先使用从原图提取的纹理层级，靠近时加载原分辨率。大图被切成不超过 960 KiB 的分片，按顺序拼回原文件再解码。
- 更远的建筑、地形和光照等待精细块时使用已有轮廓、测绘地形和基础光照衔接。桌面精细画质的雾化终点仍为 745 米，阴影相机远平面仍为 240 米。

## 资源及发布

主菜单和地图列出的 20 个起点及其顺序写在 `src/destinations.js`，都在校园中部步行范围内；其余地点仍可在地图里搜到，旧链接也照常有效。菜单的 60 张分时段照片来自真实场景（WebGPU）。构建后运行 `node tools/menu-previews.mjs` 可重新拍摄。那一排起点用的 60 张小图（320 × 180，共约 370 KB）由 `python tools/menu-small.py` 从照片缩出，需要 Pillow，照片更新后重跑一次。两步都完成后再次构建。`tools/verify-site.mjs` 会核对照片和小图是否齐全。

网页从模块化 Blender 主场景读取 434 栋建筑、266 个地块、街具、树位以及 96 处花坛。Main Mall 沿用 UE5 红橡网格，位置、树高和朝向来自新版测绘数据。网页复用原有扫描贴图和天空全景。建筑与街具分区后，浏览器使用 `src/tile-codec.js` 无损还原网格。

`public/` 已包含全部运行资源。仅在重新导入场景时才需要源工程及专用模型，参见[导入、烘焙和校验](tools/campus/README.md)。

推送到 `main` 会触发 [GitHub Pages 工作流](.github/workflows/pages.yml)。Ubuntu 构建任务先用 `tools/repack.py` 把 `dist/` 里的数据文件压得更紧（无损，逐个解压比对，`public/` 不变），再检查关键文件和站点体积，然后发布 `dist/`。压好的文件存入 Actions 缓存，下次只压有变化的；缓存失效时要全部重压，构建会多花几分钟。也可以在 Actions 中手动运行。

校园地面的高度来自不列颠哥伦比亚省 2025 年的机载激光测量（LidarBC，GeoBC），为配合道路、建筑、台阶和挡墙做过修改，不是原始测量值。室外台阶、挡墙以及长椅、护柱、自行车架、路灯等小物件的位置和尺寸，量自 Metro Vancouver 2025 年的正射航拍和同一次激光测量；航拍图本身不在本仓库和网站里，部分尺寸为估计。Contains information licensed under the [Open Government Licence – British Columbia](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc). Contains information licensed under the [Open Government Licence – Metro Vancouver](https://open-data-portal-metrovancouver.hub.arcgis.com/pages/Open%20Government%20Licence).

素材和数据各有授权条件，请参阅[来源与署名](https://zijiazhang.github.io/ubc-threejs/credits.html)、[橡树叶贴图许可](public/trees/red-oak/LICENSE-leaf.txt)和[第三方软件许可](public/THIRD-PARTY.txt)。
