# 万能位置工具 · Blender Universal Position Tools

在 Blender 的同一个侧栏里完成落地、贴合、对齐、精确变换和批量排列。可以先记录每个物体的变换，比较多个随机方案，再恢复到记录时的位置、旋转和缩放。

**[下载插件 ZIP](https://github.com/arbenk/Blender-Universal-Position-Tools/releases/latest/download/universal_position_tools.zip)** · [版本记录](https://github.com/arbenk/Blender-Universal-Position-Tools/releases) · [反馈问题](https://github.com/arbenk/Blender-Universal-Position-Tools/issues)

扩展声明支持 Blender 4.2 及以上版本，已在 Blender 5.2 LTS 测试。界面为中文，可与「放置 & 对齐」同时启用。

![Blender 5.2 实机截图，使用排列页将九个物体绕 3D 游标排成一圈](docs/images/layout.png)

## 安装与入口

1. 下载上方的 **universal_position_tools.zip**，保持压缩状态。GitHub 自动生成的 Source code 压缩包用于查看源码。
2. 打开 Blender → 编辑 → 偏好设置 → 获取扩展，在右上角菜单选择 **从磁盘安装（Install from Disk）**。
3. 选中下载的 ZIP，安装并确认已启用「万能位置工具」。
4. 在 3D 视图进入 **物体模式**，按 **N** 展开侧栏，点击 **万能位置**。

## 六个页面

| 页面 | 常用操作 |
| --- | --- |
| 放置 | 放置地面、顶端放置、沿目标局部轴紧贴、沿指定方向碰撞 |
| 对齐 | 外贴合、内码齐、按质心或包围盒中心或原点对齐、均匀分散与指定间隙 |
| 变换 | 世界轴或局部轴步进、绕支点旋转、倍率缩放、指定长度、匹配激活物体 |
| 定位 | 选择定位点、移到游标或指定坐标、交换位置、吸附网格、查看两原点距离 |
| 排列 | 按原点间距排成直线或网格，围绕游标排成圆环或圆弧 |
| 随机 | 分轴设置位置和旋转范围、等比缩放、自动换种子、从记录重新随机 |

### 怎样让球落进碗里？

- **指定碗作为目标**。先选球，再按住 Shift 选碗，让碗成为激活物体。打开「放置 → 紧贴」，仅选碗的局部 Z 轴，点击「紧贴」。多个球会各自靠近，碗保持不动。可多选轴，按 X、Y、Z 顺序计算。沿某轴碰不到表面时，会贴到该轴的包围盒边界。
- **沿重力方向寻找最近表面**。只选球，让碗保持可见且未选中。在「轴向碰撞」选择世界坐标和 −Z。球会直接移到前方首次接触的位置，未命中则保持原位。选中的物体互不阻挡。局部模式使用每个移动物体自己的轴。
- **只需放到地面**。点击「放置地面」将最低点移至世界 Z = 0。「顶端放置」使用最高点。勾选「保持相对位置」后，所有选中物体共用同一位移。

| 放置与碰撞 | 对齐与分散 |
| --- | --- |
| ![放置页](docs/images/place.png) | ![对齐页](docs/images/align.png) |

### 精确移动与定位

在「变换」输入步长后点击轴向按钮。旋转和倍率缩放可以使用各自原点、选区中心、激活物体或 3D 游标作为支点。要按某个尺寸调整模型，输入目标长度，勾选「等比缩放」并点击需要匹配的轴。

在「定位」选择底面中心，点击「到游标」即可把包围盒底面中心放到游标处。保持相对位置时，使用各物体定位点的平均值。选两个物体还可交换位置或查看原点距离。

| 变换 | 定位 |
| --- | --- |
| ![变换页](docs/images/step.png) | ![定位页](docs/images/locate.png) |

### 排成一圈，再试不同随机方案

1. 选中已有物体，把 3D 游标放在圆心。进入「排列 → 圆弧」，平面法线选 Z，圆心角设为 360°，调整半径后点击「排列选中物体」。排列只移动所选物体，不创建副本。
2. 点击 **记录变换**。每个物体保留一份记录，再次记录会覆盖上一份。
3. 打开「随机」，设置 X、Y 的偏移范围和 Z 轴旋转范围。不需要变化的分量设为零。
4. 勾选 **随机种子**，每点一次「随机变换」都会更换种子。再勾选 **从记录重新随机**，每次都从同一布局开始。未勾选后者时，变换会逐次叠加。
5. 想复现效果时，取消勾选「随机种子」，保留种子数值、记录、选区、物体名称和参数。点击「恢复变换」可以回到记录时的状态。

![随机页面与随机位置、旋转和等比缩放效果](docs/images/random.png)

## 使用限制

- 紧贴和碰撞按实际网格表面计算，不运行物理模拟。高面数模型可能需要更长时间。
- 约束、驱动和非均匀缩放父级可能影响最终变换。常规操作可用 Ctrl+Z 撤销。
- 若侧栏按钮不可用，请检查当前模式、选中数量以及激活物体。

## 构建与测试

在项目根目录用 PowerShell 执行以下命令。将 blender 换成可执行文件的完整路径也可以。测试在独立的后台场景中运行。

~~~powershell
New-Item -ItemType Directory -Force dist
Compress-Archive -Path __init__.py,extras.py,contact.py,README.txt,blender_manifest.toml -DestinationPath dist/universal_position_tools.zip -Force
blender -b --factory-startup --python-exit-code 1 -P test_blender.py
~~~

扩展 ID 为 `universal_position_tools`。许可证为 [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html)。
