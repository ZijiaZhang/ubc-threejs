# UBC Vancouver 校园漫步

[进入校园](https://zijiazhang.github.io/ubc-threejs/) · [Main Mall 南端](https://zijiazhang.github.io/ubc-threejs/?view=southloop) · [傍晚的逆光树叶](https://zijiazhang.github.io/ubc-threejs/?view=veins&light=gold) · [光照对比](https://zijiazhang.github.io/ubc-threejs/compare/)

![Main Mall 橡树与光影](public/compare/after22.jpg)

用 Three.js 和 WebGL 2 在第一人称视角下探索 UBC 温哥华校区。可在地图上选择 22 个地标，沿 Main Mall 穿过 214 棵红橡树，在日间和傍晚之间切换，听脚步声和周围的环境声。这是独立制作的非官方项目。

首次进入需要下载高分辨率贴图和附近的场景数据，建议使用宽带和开启硬件加速的桌面浏览器。性能有限时可选择[流畅画质](https://zijiazhang.github.io/ubc-threejs/?quality=low)。

## 操作

| 操作 | 桌面 |
| --- | --- |
| 行走、快走 | WASD 或方向键，按住 Shift 快走 |
| 环顾 | 拖动鼠标 |
| 打开地图 | M |
| 切换时段、开启声音 | 右上角的太阳和扬声器按钮 |
| 开关烘焙间接光 | B |
| 切换界面、全屏、性能统计 | H、F、P |

触屏上，左侧滑动行走，右侧拖动环顾。点击左下角的地图可以选择目的地。

## 本地运行

使用 Node.js 24，进入仓库目录后执行

```sh
npm ci
npm run dev
```

在浏览器中打开终端显示的本地地址。场景需要通过 HTTP 或 HTTPS 加载。

- `npm run build` 在 `dist/` 生成可部署到子目录的静态站点。
- `npm run preview` 在本地预览构建结果。
- `npm test` 在构建后自动启动临时预览服务，用本机安装的 Chrome 进行漫游测试，截图写入 `test-results/`。

## 资源及发布

`public/` 包含运行所需的模型、纹理、地形和两套烘焙光照。建筑和街具按区块加载，浏览器使用 `src/tile-codec.js` 无损还原网格。开发和部署无需 Blender 或 Unreal Engine。只有重新导入原始导出数据时才需要 `tools/pack-tiles.mjs`。

推送到 `main` 会触发 [GitHub Pages 工作流](.github/workflows/pages.yml)。Ubuntu 构建任务检查关键文件和站点体积后发布 `dist/`。也可以在 Actions 中手动运行。

素材和数据各有授权条件，请参阅[来源与署名](https://zijiazhang.github.io/ubc-threejs/credits.html)、[橡树叶贴图许可](public/trees/red-oak/LICENSE-leaf.txt)和[第三方软件许可](public/THIRD-PARTY.txt)。
