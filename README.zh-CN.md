# Toon Bridge

[English](README.md) · **简体中文**

**把 Maya 镜头渲染成波普漫画、赛璐璐动画或黑白漫画，渲染由 Blender 在后台完成。**
全程不用离开 Maya：选一个风格，点击**渲染**，完成的画面会自动回到面板里。

- **一个面板，三个步骤**：选择风格、检查场景、渲染。
- **四种风格**：波普艺术漫画（半调网点、排线、墨线、套色错位、一拍二）、2D 赛璐璐、黑白漫画和 2D 平涂。
- **可控**：风格强度可按整个场景或单个物体调节，支持实时灯光同步，并带有节点式外观编辑器。
- **界面语言**：English、简体中文、Español。

**需要安装**：Autodesk Maya（已在 2026 和 2027 上测试）和 [Blender](https://www.blender.org/download/) 4.2
或更高版本（已在 5.3 上测试）。已在 macOS 和 Windows 上测试过，Linux 尚未测试。

**获取方式**：下载[最新版本](https://github.com/JerryXu52/Toon-Bridge/releases/latest)，
解压到一个固定的位置，然后把 `drag_into_maya.py` 拖进 Maya 视口。

作者：**Jianrui (Jerry) Xu**，SVA MFA Computer Arts。基于 [MIT 许可证](LICENSE)，可免费使用。

![通过 Toon Bridge 渲染的演示镜头](docs/images/demo_pop.gif)

*演示镜头：在 Maya 中完成建模、绑定、动画和灯光，再通过 Toon Bridge 由 Blender EEVEE 渲染成波普漫画风格。*

| ▶ 视频 | |
|---|---|
| [**演示视频**](docs/video/toon_bridge_demo.mp4)（43 秒） | Maya 渲染与 Toon Bridge 并排对比、印刷效果开关对比、外观库、摄影机匹配 |
| [**现场演示脚本**](docs/PRESENTATION_DEMO.md)（英文） | 用屋顶场景做现场演示的分步说明 |
| [**压力测试视频**](docs/video/stress_test.mp4)（35 秒） | 用 Maya 自带的示例场景测试：扫描人物、机器人绑定和小镇环境 |

---

## 使用方法

<img src="docs/images/panel_zh_CN.png" align="right" width="300" alt="Maya 中的 Toon Bridge 中文面板">

**安装（只需一次，作为 Maya 插件）**
1. 安装 **Blender 4.2 或更高版本**（已在 5.3 上测试）。在 Mac 上会自动从 `/Applications` 中找到它。
2. 下载[最新版本](https://github.com/JerryXu52/Toon-Bridge/releases/latest)并解压（也可以克隆本仓库）。
   之后请不要移动这个文件夹，因为 Maya 会直接从这里运行工具。
3. **把 `drag_into_maya.py` 拖进 Maya 视口**。它会把插件（`plug-ins/toonBridge.py`）注册为 Maya 模块，
   在插件管理器中勾选*自动加载*，并在 Maya 菜单栏中添加 **Toon Bridge** 菜单。以后启动 Maya 无需再做任何操作。

**每个镜头：一个面板，三个步骤**（*Toon Bridge → 打开 Toon Bridge*）

| | 步骤 | 操作 |
|---|---|---|
| **1** | **选择风格** | 点击一张风格卡片：**波普艺术漫画**、**2D 赛璐璐**、**黑白漫画**或 **2D 平涂**。所有物体会立即得到外观（工具按英文名称判断：*head* 用皮肤外观，*eye* 用眼睛外观，*ground/floor/roof* 用地面外观）。可以在列表中单独修改任何物体。 |
| **2** | **检查场景** | 自动运行。如果有红色项目，点击**全部修复**。 |
| **3** | **渲染** | 选择*当前帧*、*播放范围*或*自定义*，然后点击大的**渲染**按钮。Blender 渲染时 Maya 仍可正常使用。勾选**实时灯光同步**后，每次修改 Maya 灯光（颜色、强度、角度、阴影、锥角等），当前帧都会重新渲染。 |
| ▶ | **结果** | 画面渲染完一帧就显示一帧。可以**播放**，也可以保持勾选*跟随 Maya 时间轴*并拖动时间轴查看。**在视口中显示**会把卡通画面放到摄影机上，直接在 Maya 视口中拖动查看。**导出 MP4** 会生成视频（使用 Blender 自带的编码器，无需安装其他软件）。 |

点击顶部的小 **🌐** 按钮，可以在 English、简体中文和 Español 之间切换界面语言
（[详见下文](#界面语言english简体中文español)）。所有功能也都在 **Toon Bridge** 菜单里
（*渲染当前帧*、*渲染镜头*、切换风格、*语言*和*演示场景*），还可以用命令调用：`toonBridge -renderShot;` /
`cmds.toonBridge(style="cel")`。线条样式、颜色错位、一拍二、背景颜色位于**线条、印刷与输出**中；输出文件夹和文件格式位于**渲染设置**中。

**试一试**：*Toon Bridge → 播放演示* 会生成屋顶场景，并配合字幕自动操作一遍面板（约 40 秒）。
也可以打开 *Toon Bridge → 演示场景 → 屋顶跳跃*，然后点击**渲染**。

**制作自己的外观：外观编辑器**（*Toon Bridge → 外观编辑器…*、**编辑外观…**按钮，或在列表中双击物体）。
每个外观都是一个 EEVEE 节点图。编辑器的显示方式与 Blender 的节点编辑器相似，每个节点都可以修改；
编辑时 Blender 会在后台渲染预览，预览对象可以是样本球，也可以是**镜头中的当前帧**：

![外观编辑器](docs/images/look_editor_zh_CN.png)

| 节点 | 可以修改的内容 |
|---|---|
| **色阶**（Color Ramp，常量插值） | 拖动色标，双击添加色标，为每个色阶选择颜色 |
| **基础色** | 物体的 Maya 颜色，或固定颜色 |
| **饱和度** | 0–2.5 |
| **高光** | 开关、糙度、截断阈值、颜色 |
| **半调网点** | 开关、每屏网点数、网点起始阈值、最大网点、角度、网点颜色 |
| **排线** | 开关、暗度阈值、每屏线数、宽度、角度、墨色 |
| **边缘光** | 开关、边缘阈值、颜色、叠加或替换 |
| **描边** | 开关、宽度、颜色（3D 描边样式） |

点击可选节点标题上的圆点可以关闭该节点；连线会绕过它（显示为虚线），和 Blender 中静音的节点一样。

**完整节点图**：切换到**完整节点图**，可以查看并编辑 Blender 实际生成的 EEVEE 节点树
（波普艺术漫画：54 个节点、67 条连线），包括每一个 Math 节点：

![完整节点图](docs/images/node_graph.png)

| 操作 | 方法 |
|---|---|
| 修改数值 | **在节点上左右拖动**（按住 Shift 微调），或**点击后输入**（可以输入 `1/3`） |
| 修改颜色、设置或复选框 | 直接**在节点上**点击：拾色器、Blender 的下拉菜单、开关 |
| 编辑其他内容（向量、渐变、标签） | 使用右侧的属性面板 |
| 连接、重新连接、断开连线 | 从输出拖到输入；把已连接的输入拖开即可断开 |
| 添加节点（50 种，按 Blender 菜单分类：Input、Shader、Texture、Color、Converter、Vector、Layout、Group） | 右键点击节点图，或按 **Shift+A** |
| **节点组** | 选中节点 → **Ctrl+G**；按 **Tab**（或双击）进入，再按 Tab 返回；**Ctrl+Alt+G** 解组；通过 *Add → Group* 添加更多副本 |
| **框** | 选中节点 → **Ctrl+J**；拖动框会移动其中所有节点；**Alt+P** 把节点移出框 |
| **转接点** | 右键点击连线 → *在此插入转接点*（或 *Add → Layout → Reroute*） |
| **图像纹理** | 点击节点上的图像行，或使用属性面板中的*浏览…*（带缩略图） |
| 整理节点图 | 右键 → *整理所有节点*（Blender 的模板节点图会自动排列） |
| 删除 / 静音 | **X** 或 Delete / 右键菜单 |
| 浏览视图 | 滚轮缩放，中键拖动或 Alt+拖动平移，**F** 显示全部 |
| 撤销 / 重做 | **Ctrl+Z** / **Ctrl+Shift+Z** |

![节点组、框和节点上的数值](docs/images/node_graph_layout.png)

每次修改后，Blender 会在后台重建节点图（约一秒）并传回准确的版本，因此接口的显示和隐藏与 Blender 一致
（例如把 Mix 节点切换为 *Float* 后，颜色输入会隐藏），预览也会同时更新。用这种方式编辑的外观会保存完整节点图，
并用它来渲染；**重置为简易控制**可以回到模板。**保存外观**会写入 `blender/looks.json`，下次渲染时生效。
想制作自己的外观，可以先复制一个现有的。如果更想在 Blender 自己的节点编辑器里制作节点树，请编辑
`blender/look_library.blend`，并为该外观勾选*使用 look_library.blend 中手动编辑的版本*。

<br clear="right">

### 渲染设置

位于第 3 步，并随场景保存。折叠时，标题上会显示摘要，例如 `1920×1080 · 16 采样 · RTX 3070 Ti`。

* **输出尺寸**：使用 Maya 渲染设置、预设（720p、1080p、1440p、4K、正方形、竖屏）或自定义尺寸，并可按 25% 到 200% **缩放**。线条、网点和排线会随之缩放，所以 50% 的测试图和最终效果一致。
* **质量**：抗锯齿**采样**（草稿 4、良好 16、高 32、最佳 64）、**边缘柔和度**（像素过滤）、**阴影细节**，以及**运动模糊**和快门（单位为帧）。
* **设备**：Blender 渲染所用的 **GPU**（点击“检测”列出可用显卡）、**图形 API**（Vulkan；驱动有问题时可改用 OpenGL），以及 Blender 可用的 **CPU 线程**。EEVEE 始终在 GPU 上着色；CPU 负责载入场景和绘制 2D 墨线。Blender 的 CPU 渲染器 Cycles 无法绘制这些外观。
* **文件**：**格式**可选 PNG（8/16 位）、JPEG、TIFF（8/16 位）、OpenEXR（16 位半浮点或 32 位浮点，线性光，适合合成）或 WebP，并可按格式设置质量或压缩方式。EXR 帧会在 `frames/preview/` 中附带 PNG 预览供面板显示。JPEG 不支持透明：透明背景会变成背景颜色。
* **保存到**：场景旁边（`toon_bridge/<场景名>/`）、Maya 项目的 images 文件夹（`images/toon_bridge/<场景名>/`）或自选文件夹。帧范围保存在 `frames/` 中，单帧保存在 `current_frame/frames/` 中。面板会显示该文件夹（“打开”），渲染完成后还会显示写入的文件（“复制路径”）。

### 印刷效果

位于第 3 步的“线条、印刷与输出”中，并随场景保存：

* **颜色错位**会移动红色和蓝色色版。**错位随深度增加**会让主体保持清晰，并让更近或更远的部分分离成色版。开启景深时，以摄影机的焦点距离为清晰位置。
* **网点**：“在画面上”是印刷效果；“在物体表面上”会让网点和排线跟随物体移动。
* **纸张**会添加纤维纹理，以及深色油墨未覆盖纸面处的小白点。

* **保存合成用图层**会在帧旁边写入 `layers` 文件夹：不含墨线的颜色、墨线、距离（EXR，单位为米），以及每个物体的纯色（对应关系见 `mattes.json`）。

### 渲染中断或出错时

* 点击**取消**或 Blender 意外停止后，**继续上次渲染**只会渲染缺少的帧，并使用渲染开始时的场景。
* **日志 → 保存问题报告…**会生成一个 zip 文件，包含版本、场景检查、设置、日志和 `shot.json`。其中有物体和贴图的名称，但没有几何体或图片。

### 风格强度、光照亮度与共用场景

- **风格强度**（第 1 步）：100% 为完整风格，0% 为简洁的双色调赛璐璐。它会同时减弱网点、排线、边缘光、颜色错位和阴影色调。*所选物体的风格强度*可以为选中的物体或整个组单独设置，并与场景的数值相乘。
- **灯光强度**：灯光的方向决定阴影边缘的位置，强度决定颜色的明亮程度。*设为标准光照*会把当前灯光作为基准，在这个亮度下外观会显示其原本的颜色。使用点光源、聚光灯或区域光的场景仍沿用旧的方式，强度只会移动阴影边缘。
- **匹配之前的渲染…**：从任意一次渲染的 `shot.json` 中复制灯光、背景、图像尺寸和线条设置。场景原有的灯光只会被隐藏，不会被删除。
- **角色 + 载具…**：把两个文件引用到一个新场景中，按两者的真实尺寸将载具缩放到与角色匹配，放在同一个地面上，并只保留一套灯光。

测试：`mayapy tests/scene_setup_smoke.py`、`python3 tests/test_styles.py`。

![角色与载具在同一场景中，风格强度 60%](docs/images/shared_scene.jpg)

### 界面语言：English、简体中文、Español

点击面板右上角（Blender 标志旁）或外观编辑器右上角的小 **🌐** 按钮，选择 **English**、**简体中文**或
**Español**，也可以使用 **Toon Bridge ▸ 语言**菜单。菜单、面板、检查信息和外观编辑器会立即切换。
面板会保留你的设置，外观编辑器会保留未保存的修改。在你选择之前，Toon Bridge 会跟随 Maya 的界面语言；
选择之后会记住你的选择（首选项 `toonBridgeLanguage`）。Blender 的节点名和接口名保持 Blender 中的写法。

<p>
<img src="docs/images/panel_zh_CN.png" width="300" alt="简体中文面板">
<img src="docs/images/panel_es.png" width="300" alt="西班牙语面板">
</p>

![西班牙语的外观编辑器](docs/images/look_editor_es.png)

翻译保存在 `toon_bridge/locales/zh_CN.json` 和 `es.json` 中，以英文原文为键；没有翻译的内容会显示英文。
要添加新语言，在该文件夹中添加一个文件，并在 `toon_bridge/i18n.py` 的 `LANGUAGES` 中加一行即可。
运行 `python3 tests/test_i18n.py --missing` 可以列出尚未翻译的内容。

## 项目由来

Toon Bridge 最初是我在 SVA 的一个研究项目。下面介绍它的设计过程、工作原理、测试方法和目前的不足。

### 最初的目标

我的提案（[docs/PROPOSAL.md](docs/PROPOSAL.md)，英文）中有两个想法：**Maya–Blender 卡通桥接工具**和
**Maya 场景预检**工具。我当时提出的问题是选其中一个，还是把两者结合。最后我选择 **Toon Bridge** 作为研究目标，
并保留了一个小型的**预检**步骤，在把内容发送到 Blender 之前先检查场景，也就是提案中的“结合”方案。

思路是这样的：Maya/Arnold 中的卡通着色（`aiToon`）不够灵活，而且在视口里看不到卡通效果。在 Blender 中，
这种效果只需要几个节点（Shader to RGB → 常量插值的 Color Ramp），但这些节点只存在于 EEVEE，无法*转换*到 Arnold。
所以我换了一种做法：让 Blender 充当 Maya 的风格化渲染器。

**提案中的最小可行版本**：一个按钮，用我的卡通材质在 Blender 中渲染当前帧，并在 Maya 中显示。
✅ 已完成：**渲染当前帧**实现了这一点，**渲染镜头**则可以渲染整段动画。

## 哪些地方改变了，为什么

| 提案 | 实际做法 | 原因 |
|---|---|---|
| 用 Alembic **或 USD** 传输几何体 | 几何体用 **Alembic**，摄影机、灯光和外观用 **shot.json** | Alembic 会逐帧烘焙蒙皮和变形网格，Blender 导入也很可靠。摄影机和灯光以 Maya 原始数值传输，因此转换代码集中在*一个经过测试的文件*里，而不是分散在两个导入器中。 |
| 在 .blend 中手工制作外观库 | 外观是**数据**（`looks.json`），由脚本生成 `look_library.blend` | 可重复生成，也便于比较差异。仍然可以在 Blender 中手动编辑材质：render.py 会按名称从 .blend 中追加。 |
| 赛璐璐（3D 转 2D）外观 | 以**波普漫画**为主要风格，同时保留赛璐璐外观 | 测试赛璐璐外观后，我想要更强烈、更有印刷漫画感的风格：屏幕空间网点、排线、套色错位和一拍二动画。 |
| 用 **Line Art** 或反向外壳描边 | **两种线条样式**：2D 墨线（Freestyle，默认）和 3D 外壳描边 | 外壳是 3D 的，线条会随距离变细，看起来仍像 3D。为了得到真正的 2D 效果，我加入了像素宽度恒定的 Freestyle 线条和内部折痕线。 |
| 预检作为单独的工具 | 预检**内置**在桥接工具中（7 项检查，其中 3 项可一键修复） | 即提案中的“结合”方案：检查桥接所需的条件（名称唯一、外观、灯光等）。 |
| 在视口中显示 Maya 预览 | 用 **rampShader** 作为替代材质进行视口预览 | 提案中没有：加入它是为了让使用者在渲染前就能在 Maya 中看到色阶。 |
| 实时连接（“快速预览当前帧”按钮） | 未制作；当前帧本来就只需**约 1.6 秒** | Blender 的后台启动速度足够快，这个镜头不需要常驻服务器。 |

## 波普漫画风格

| 效果 | 实现方式 |
|---|---|
| **半调（Ben-Day）网点**，越暗越大 | Shader to RGB 提供明暗值；在**屏幕空间**（Texture Coordinate → Window）中用 45° 点阵绘制网点，光线越暗半径越大 |
| 最暗处的**排线** | 明暗值低于阈值的地方，绘制屏幕空间的斜线 |
| **平整、鲜明的颜色** | 亮部/暗部色阶化并提高饱和度；阴影偏紫而不是灰色 |
| **彩色边缘光** | Layer Weight（facing）高于阈值时，混入青色或洋红色的边缘颜色 |
| **墨线** | 像素宽度恒定的 Freestyle 线条（轮廓 + 折痕） |
| **套色错位** | 每帧渲染后，红色版向右下移动、蓝色版向左上移动 N 个像素（在 Blender 中用 numpy 完成） |
| **一拍二** | 每隔一帧渲染一次，每张画面保持两帧，形成手绘动画的节奏 |

外观：`pop_comic`（保留 Maya 颜色）、`pop_skin`、`pop_ground`。面板选项：颜色错位（像素）、一拍二。

## 成果

* **Maya 面板**（`toon_bridge/ui.py`），可停靠，分为三个步骤和结果区：
  1. **选择风格**：风格卡片、风格强度，以及物体与外观列表
  2. **检查场景**：红绿灯式检查，可以安全修复的项目带有**修复**按钮
  3. **渲染**：当前帧、播放范围或自定义范围；Blender 渲染时 Maya 仍可使用
  4. **结果**：画面随渲染进度显示；播放、在视口中显示、渲染视图、导出 MP4、**在 Blender 中打开**
* **31 种外观**（`blender/looks.json`）：5 种用于角色，14 种用于载具，另有 12 种通用外观：**波普漫画、波普皮肤、
  波普地面**（半调网点）、2D 赛璐璐（动漫双色调，冷色阴影）、2D 地面、卡通（保留 Maya 颜色）、动漫皮肤、漫画赛璐璐、
  赛璐璐金属（色阶 + 高光 + 边缘光）、手绘地面、2D 平涂、漫画。
* **两种线条样式**：*2D 墨线*（Freestyle；屏幕宽度恒定，轮廓 + 折痕）或 *3D 描边*（每个外观可单独设置宽度），也可以两者都用。

  ![外观一览](docs/images/look_sheet.png)

* **精确转换**：坐标轴（Y 轴向上 → Z 轴向上）、单位（厘米 → 米）、摄影机胶片背与适配方式，以及平行光强度。
  代码在 `toon_bridge/convert.py` 中，并有测试。
* **演示镜头**（`demo/toon_demo.ma`，由 `demo/make_demo_scene.py` 生成）：一个会弯曲和跳跃的蒙皮角色、
  一架悬浮的无人机、树木、岩石、路牌、带变焦的移动摄影机，以及在镜头中移动的太阳。

每个部分的工作原理和原因：**[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)**（英文）。

```
 MAYA                                          BLENDER（后台运行：blender -b）
 外观面板：每个网格带 toonLook 标记               look_library.blend（由 looks.json 生成）
 渲染前检查                                      render.py：
 导出：scene.abc（几何体 + 动画）           ──►    导入 Alembic（厘米→米，Y→Z 向上）
       shot.json（摄影机、灯光、外观）       ──►    追加外观，按名称指定，添加描边
 QProcess 运行 Blender 并读取进度           ◄──    根据 shot.json 设置摄影机和灯光（convert.py）
 在面板 / 渲染视图中显示画面                 ◄──    EEVEE → frames/toon.####.png + toon_shot.blend
```

## 命令行与脚本

```bash
mayapy toon_bridge/batch.py shotA.ma shotB.ma --out renders --frames 1-48 --fix     # 渲染多个场景，无需打开 Maya
mayapy tests/run_end_to_end.py --all --pop     # 演示镜头：生成、检查、导出、渲染所有帧并验证
mayapy tests/stress_scenes.py                  # 用 Maya 示例场景测试（并生成 GIF 和视频）
blender -b --factory-startup --python blender/render.py -- path/to/shot.json [--frame 12] [--preview]
blender -b --python blender/build_library.py -- --sheet docs/images/look_sheet.png   # 重新生成外观库
```
`batch.py` 还支持 `--camera`、`--style`、`--preview`、`--layers` 和 `--resume`。它从不保存场景；只有全部场景渲染成功时，退出代码才是 0。

在 Maya 的 Python 中：`toon_bridge.exporter.export_shot(camera, start, end, folder)` 导出镜头；
`toon_bridge.launcher.build_command(shot_json)` 返回对应的 Blender 命令。

## 如何验证

| 检查 | 结果 |
|---|---|
| `python3 -m unittest discover tests`（转换计算、节点图模型、外观、风格、多语言） | 45/45 通过 |
| `mayapy tests/camera_cases.py`：胶片偏移、胶片平移、镜头挤压、摄影机缩放、后缩放、过扫描适配、正交摄影机、非方形像素、镜像实例；Maya Software 与 Blender 对比 | 9/9：98–99% 的像素一致，中心偏差不超过 1.1 像素 |
| `blender -b --factory-startup --python tests/light_match_blender.py` | Maya 强度 1.0/0.5/1.5 → Blender 0.500/0.400/0.600，与 Maya 的 Lambert 结果在小数点后 3 位一致 |
| `mayapy tests/camera_match.py 36`：Maya Software 与 Blender 渲染同一帧 | **99.20%** 的像素在“物体/背景”判断上一致；其余为 1 像素宽的抗锯齿边缘（[图片](docs/images/camera_match_36.png)） |
| `mayapy tests/run_end_to_end.py --all` | 72/72 帧，1280×720，35 秒渲染完成；通过 |
| 预检测试：故意加入问题（重名、未知外观、镜像网格） | 全部检出；修复功能解决了名称和外观错误 |
| `mayapy tests/look_editor_smoke.py`：操作外观编辑器 | 45/45：在节点上拖动、输入和设置；节点组（Ctrl+G、Tab 进出、组内编辑、解组）；框、转接点、图像路径、无重叠自动排列；以及简易节点图、渐变编辑和预览。完整节点图：Blender 实际的 54 节点树、修改数值、添加 Mix 节点、切换为 Float 时接口随 Blender 显示或隐藏、连接、撤销/重做、保存，并用编辑后的节点图渲染镜头 |
| `blender -b --python tests/graph_roundtrip_blender.py` | 库中每个外观，以及一个包含框、转接点和节点组的节点图：节点树 → JSON → 重建 → 得到完全相同的 JSON |
| `python3 -m unittest tests.test_graph_model` | 节点图编辑规则：名称唯一、新连接替换旧连接、删除节点时同时删除连线 |
| `python3 -m unittest tests.test_lookdefs` | 库中每个外观都符合模板；旧格式可以转换；保存后再读取，内容一致 |
| `mayapy tests/ui_smoke.py`：加载插件并操作真实面板 | 57/57：加载/卸载插件、风格卡片按名称指定外观、单独设置物体外观、全部修复、通过后台 Blender 渲染单帧和范围、查看器跟随时间轴、摄影机图像平面、导出 MP4、渲染设置（尺寸、缩放、交换、恢复默认、格式、刷新后保留保存位置） |
| `mayapy tests/scene_setup_smoke.py` | 19/19：匹配之前的渲染、角色 + 载具场景（比例、地面、一套灯光）、场景和组的风格强度、标准光照；线条选项和强度在刷新、保存和重新打开后保持不变 |
| `python3 tests/test_styles.py` | 按完整单词从名称推断外观：`Door_Rear` 不会被当成耳朵（ear），`Headlight` 不会被当成头（head） |
| 在 Maya 2026 中通过真实面板对一辆 510 个网格的汽车进行现场测试（2026-12-16，[图片](docs/images/vehicle_test.jpg)） | 强度 40% 和 100%、实时同步下主光减半，以及*匹配之前的渲染*均可正常渲染，每帧 1920×1080 约 10–15 秒。渲染视图显示的像素值与文件完全一致（背景 192, 114, 206）；修复前显示为 208, 153, 199 |
| `mayapy tests/light_types.py`：点光源、聚光灯和区域光，两种距离、三种衰减，对比 Maya Software 与 Blender | 19/19，主体处亮度与 Maya 相差不超过 0.05 |
| `blender -b --factory-startup --python tests/print_smoke_blender.py` | 15/15：画面加墨线图层与 Freestyle 直接渲染的结果一致、线宽、墨线重复使用、随深度变化的套色错位、纸张、跟随物体移动的网点 |
| `python3 tests/batch_smoke.py` | 9/9：用命令行渲染真实场景文件：一个场景出错不影响其他场景、图层、继续渲染、清晰的错误信息、场景文件保持不变 |
| `mayapy tests/limits_smoke.py` | UDIM 贴图、一个网格两种材质、镜像网格（与原网格完全一致）、画面边缘的套色错位、Arnold 灯光（替代节点） |
| `python3 tests/test_i18n.py` | 全部 392 条界面文字都有中文和西班牙语翻译，`%d`/`%s` 占位符及顺序一致 |
| `mayapy tests/i18n_smoke.py --shots docs/images` | 34/34：用每种语言生成面板和外观编辑器，按钮上没有残留英文；重建后的面板保留帧范围、质量和高级设置；外观编辑器保留未保存的修改 |
| `mayapy demo/make_video.py` | 用 3 种方式渲染镜头（Maya Software、外壳描边、墨线）并生成演示视频 |

![摄影机匹配](docs/images/camera_match_36.png)

### 压力测试：真实角色与环境（`mayapy tests/stress_scenes.py`）

演示镜头是我自己制作的简单场景，所以我还用 Maya 2026 自带的示例场景完整测试了整个工具：
打开 → 预检并修复 → 环绕测试摄影机 → 导出 48 帧 → 以波普风格渲染。
**▶ [压力测试视频](docs/video/stress_test.mp4)**

| 角色：带绑定的扫描人物 | 角色：机器人绑定 |
|---|---|
| ![](docs/images/stress_eric.gif) | ![](docs/images/stress_robot.gif) |
| **角色：10 万面扫描模型** | **环境：小镇** |
| ![](docs/images/stress_sophia.gif) | ![](docs/images/stress_room.gif) |

| 场景 | 难点 | 结果（48 帧） |
|---|---|---|
| `rp_eric_rigged_HIK_arnold` | 扫描人物，HumanIK 绑定（142 个关节，已蒙皮），未安装 Arnold 却使用 Arnold 着色器，颜色贴图位于合成节点之后 | 正常，7.5 秒。通过向上游搜索未知着色器找到了贴图 |
| `M4Y4-B07` 机器人绑定 | 23 个网格，10 个蒙皮簇，表情控制网格，standardSurface + 贴图 | 正常，7.1 秒。预检修复了 **10 个重名**；控制器形状已排除 |
| `rp_sophia_posed_100k_arnold` | 100,002 面扫描模型，带贴图 | 正常，14.6 秒 |
| `Interactive_LightingAndShading`（小镇） | 环境：63 个网格，39,803 个面，`houses:` 命名空间，30 个带贴图，4 盏非平行光 | 正常，20.6 秒。预检修复了去除命名空间后产生的 **40 个重名** |
| `TutorialBuildingDemo` | 教程场景，打开时会运行界面脚本 | 关闭脚本节点后正常（导致 Maya 后台模式崩溃的是这些脚本，不是本工具） |

**压力测试带来的改进**：支持贴图（发送颜色贴图，并在半调网点下做色阶化）、能找到未知或 Arnold 着色器之后的颜色贴图、
新增“仅选中的物体”选项，以及更完善的贴图检查。

**测试中发现仍需改进的地方**：照片贴图加上波普风格的饱和度提升会显得刺眼（街道变成青色和紫色）；我的关节旋转测试对
HumanIK 绑定不起作用（关节由绑定驱动），因此变形效果只在我自己的蒙皮演示角色上测试过。

## 我学到了什么

* **用二分法排查崩溃。** 面板在大约一半的运行中会让后台模式的 Maya 崩溃。逐个关闭可疑部分后发现，
  原因是导出过程中的一次 `processEvents()` 调用（在 Maya 执行命令的途中处理 Qt 事件）。移除后 5/5 次通过。
* **3D 转 2D 需要屏幕空间的线条。** 世界空间的描边（反向外壳）会随距离变细，画面看起来仍是 3D。
  Freestyle 线条的像素宽度恒定，还会绘制内部折痕，看起来更像手绘。
* **Freestyle 在物体相交处有弱点。** 角色圆形的底部埋进了地面，Freestyle 在那里画出了多余的线，
  却丢掉了真正的轮廓。把网格放到地面上就解决了；这一点也列在下面的不足中。
* **坐标系是最关键的部分。** Y 轴向上与 Z 轴向上、厘米与米、行矩阵与列矩阵、英寸与毫米、四种胶片适配模式与两种。
  写一个带测试的转换文件，再与 Maya 渲染逐像素对比，比在任何一个软件里猜测都快。
* **灯光单位是有道理的。** Blender 的日光以辐照度计算，而漫射 BSDF 会除以 π，所以日光强度等于 π × Maya 强度。
  直到渲染了测试色块并读取像素值，我才敢相信这一点。
* **卡通着色会放大噪点。** Shader to RGB 会把所有输入都色阶化，包括 EEVEE 光线追踪全局光照和软阴影的抖动，
  导致色阶边缘出现斑点。关闭它们之后，色阶就干净了。
* **反向外壳描边会在物体自身上投影。** 它在受光面形成了块状斑点。解决方法是让描边对阴影光线透明
  （Light Path → Is Shadow Ray）。
* **用一个软件驱动另一个软件**：在后台运行 Blender，用 QProcess 保持 Maya 可响应，并通过简单的逐行协议通信
  （`TOONBRIDGE FRAME …`）。必须移除 Maya 的 `PYTHONHOME`，否则 Blender 会加载 Maya 的 Python。

## 目前的不足

* **贴图**：只使用颜色贴图（不使用凹凸、法线或不透明度贴图）。
* **物体表面上的网点**按第一帧的形状平铺在每个面上，因此在圆形物体上，图案改变方向的地方可能出现接缝。
* **非二次衰减的灯光**在主体处与 Maya 一致；离灯光近得多或远得多的地方会有差异，因为 Blender 的灯光总是随距离衰减。
* **Arnold 灯光**：可以转换区域光和天穹光，但亮度尚未与 Arnold 渲染结果对比。其他 Arnold 灯光以及天穹光的图像不会转换。
* **相交处的 Freestyle 线条**：几何体互相穿插时（例如脚陷入地面）可能出现多余的线；这类镜头请使用 3D 描边。非常尖的顶端（例如圆锥）会缺少最后几个像素的描边。
* **视口预览**只是粗略的 rampShader 替代效果，并非 EEVEE 的最终外观。
* 已在 macOS 和 Windows 11（Maya 2027.2、Blender 5.3.1）上与 Maya 和 Blender 一起使用过。在 Linux 上只运行单元测试。

## 接下来的计划

* **手绘内部墨线**：画在模型上，并随模型保存。
* **Line Art 描边**，作为另一种描边样式（折痕、相交线）。
* **更快的墨线**：在大型场景中，Freestyle 约占每帧时间的 60%。（之前的想法是让 Blender 常驻运行；实测表明只能节省约一秒。）

每一轮的改进与测试结果：[docs/ITERATIONS.md](docs/ITERATIONS.md)。版本变更：[CHANGELOG.md](CHANGELOG.md)。（均为英文）

## 仓库结构

```
plug-ins/      toonBridge.py：Maya 插件（菜单、toonBridge 命令）
toon_bridge/   Maya 包：ui.py（面板）、look_editor.py（外观编辑器）、graph_editor.py（完整节点编辑器）、
               graph_model.py、node_catalog.json、lookdefs.py（外观模板）、menu.py、styles.py、looks.py、
               preflight.py、scene_setup.py、exporter.py、launcher.py、convert.py、icons/、
               i18n.py + locales/（简体中文和西班牙语界面文字）
blender/       render.py、finish.py（墨线、色版、纸张）、toon_materials.py、build_library.py、looks.json、look_library.blend、
               encode_video.py（MP4）、style_thumbs.py（风格卡片图片）、preview_look.py、
               node_graph.py（节点树 <-> JSON）、graph_sync.py、preview_scene.py、make_node_catalog.py
demo/          make_demo_scene.py、toon_demo.ma、make_video.py、
               make_presentation_scene.py、presentation.ma、prerender_presentation.py、textures/
tests/         test_convert.py、light_match_blender.py、camera_match.py、run_end_to_end.py、ui_smoke.py、
               stress_scenes.py、test_i18n.py、i18n_smoke.py、scene_setup_smoke.py、test_styles.py
docs/          HOW_IT_WORKS.md、PROPOSAL.md（原始提案）、images/、video/
drag_into_maya.py   安装脚本
```

## 许可证

[MIT](LICENSE) © 2026 Jianrui (Jerry) Xu。许可证适用于本仓库中的代码、外观和演示场景。
压力测试的图片和视频展示的是 Maya 自带的示例内容，其权利归各自所有者。
