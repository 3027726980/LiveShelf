# 拾光 · LiveShelf

Windows 本地素材整理工具。把一张实况照片的静态图和配套视频显示为一项，独立视频可单独筛选。扫描、配对、预览、复制和移动都在电脑上完成。

从 GitHub 下载的源码不含可执行文件。请先按[从源码构建](#从源码构建)生成 Windows 目录版，再按下方步骤使用。

## 第一次使用

1. 用数据线将 iPhone 中的素材复制到电脑，例如 `D:\素材\本次导入`。保留原有子目录，先不要分开 HEIC 和 MOV。也可以直接选择 NekoDrop 的接收目录。程序读取本地文件系统，不直接访问资源管理器里的「Apple iPhone」便携设备。
2. 双击 `LiveShelf.exe`。保留同目录的 `_internal` 和 `tools`。在「导入素材」页点击左侧插画或「选择素材文件夹」，也可直接拖入本地目录。右侧两个路径框支持手动输入、粘贴和浏览。
3. 为「归档位置」选择独立的文件夹，例如 `D:\素材\分类归档`。不能与来源相同或互相包含。可同时拖入两个目录，第一个用作来源，第二个用作归档位置。
4. 在右侧点选「复制」或「移动」，再选择实况照片的存放方式。首次默认复制并合存，之后沿用上次选择。点击「扫描素材」进入素材库。扫描只读取文件，涉及大量同大小视频时，比对完整内容会花些时间。
5. 点击素材查看画面、配对依据、日期和目标位置。实况或视频可静音预览前 10 秒。待确认项默认不勾选，可手动确认、拆分或保留到待确认目录。
6. 需要按勾选归档时，点右下角「复制已勾选项」或「移动已勾选项」。需要只处理本次选中素材时，右键选择「只归档选中的 … 组」。确认范围和容量后才会写入。

## 归档设置

| 选项 | 效果 |
| --- | --- |
| 复制 | 来源保持不变，创建并回读校验归档副本。 |
| 移动 | 原文件离开来源文件夹。同一卷直接重命名，跨卷先复制、核对整组文件、写入批次记录，再移除已校验的来源文件。重复项留在原处。 |
| 同一文件夹 | 一组实况的 HEIC 或 JPG 和 MOV 都放入「实况照片」。 |
| 原片与 MOV 分开 | 一组实况的图片存入「实况照片 / 原片」，动态片段存入「实况照片 / MOV」。两者仍成组显示，视频不会混入「独立视频」。 |

在素材库左上方点击「目录与设置」，调整选项后点击「返回素材库」，原有的勾选、筛选和手动分类会保留。如果改了路径，点击「放弃目录更改」可回到之前的清单，归档设置仍会保存。「重新扫描」会重建清单并重置勾选及手动分类。

设置只影响之后的归档，不会重新排列已归档文件。浏览方式和上述两项设置保存在程序旁的 `preferences.ini`，切换时自动保存。设置文件夹只读时，本次选择仍可使用。

## 浏览和多选

- **查看**点击素材库工具栏当前视图名称，可选详细信息、列表、中等图标、大图标和超大图标。没有已保存的偏好时默认显示大图标。图标会随窗口和预览栏宽度调整列数。「详细信息」含缩略图和分类标签，随窗口宽度调整显示的列。「列表」更紧凑，适合快速浏览。图标视图支持鼠标框选，缩略图在本机按需生成。
- **大图查看**可双击素材、双击右侧预览或按 Enter 打开。左右方向键按当前排序翻页，空格播放或停止静音片段，Esc 返回。翻页不会更改高亮范围或勾选项。
- **预览栏**可拖动左边缘调整宽度。按 F4 或点击搜索框右侧图标收起或展开。缩略图为裁切预览，在右侧或大图中查看完整画幅。
- **排序**可选名称、分类、拍摄时间、大小、类型、时长、修改时间。点击排序字段旁的箭头反转顺序，也可以点击详细信息的列标题。最左侧表头的勾选框可切换整个筛选结果，短横线表示只勾选了部分素材。名称按自然顺序排列，大小按整组计算。
- **Ctrl + 单击**逐个增减选中项，**Shift + 单击**连续选择，**Ctrl + A**选中当前列表，**Ctrl + F**搜索文件名或日期。切换排序或视图会保留高亮范围。
- **蓝色操作栏**在选中素材后出现，可直接勾选、取消勾选或仅勾选本次所选。点击右侧 × 清除高亮，保留勾选，并重新显示整份列表的勾选操作。
- **批量操作**或右键菜单支持勾选、取消勾选、仅勾选、反转勾选、复制文件、直接归档、批量确认分类、拆分候选、转到待确认。菜单仅对本次选中且适用的素材生效。「仅勾选」会先清除其他分类的勾选。
- **空格**反转高亮项的勾选。**Ctrl + C**把选中的源文件复制到系统剪贴板，再到资源管理器按 Ctrl + V 粘贴，成对素材会包含两份文件。
- **注意范围**。蓝色高亮代表本次选择，绿色勾选跨分类保留，底部按钮处理所有勾选项。底部和确认窗口会提示当前列表以外还有多少组勾选项。移动模式的按钮和提醒为琥珀色。右键的「只归档选中」只处理本次高亮项，即使其他分类已勾选也不会一起归档。重复项不可直接归档。
- 只挑视频剪辑时，点「独立视频」，多选需要的片段，右键「只归档选中」。再到「待确认」里检查短片。将「归档方式」设为复制可保留来源。

## 归档示例

~~~text
分类归档/
  2026-12-25/
    普通照片/   IMG_1001.HEIC
    实况照片/
      原片/     IMG_1002.HEIC
      MOV/      IMG_1002.MOV
    独立视频/   IMG_1003.MOV
    编辑记录/   IMG_1001.AAE
    待确认/     IMG_1004.MOV
  .liveshelf/  批次记录及撤销暂存
~~~

示例启用了「原片与 MOV 分开」。只创建有内容的分类。实况仍保留两个原文件，在清单中显示为一组。归档时两份文件统一以静态图命名，若有重名则两份一起加序号。归档不转码。实况分目录只改变存放位置，右键「拆成照片和独立视频」则会改变分类，适用于误配的同名候选。

## 配对与查重

- 优先使用 Apple ContentIdentifier / MediaGroupUUID。先在同目录找一图一段 MOV，再处理跨目录唯一匹配。参考 [Apple 对实况元数据的说明](https://developer.apple.com/documentation/avfoundation/avcapturephotosettings/livephotomoviemetadata)。
- 只有文件名匹配、标识缺失或冲突、有未匹配实况标记、时长不明或不超过 5 秒的未配对 MOV 默认待确认。时长只辅助筛选。导出、微信转存或第三方编辑可能去掉关联标识。误判时可取消勾选，重新扫描将重置手动决定。
- 日期优先使用拍摄或媒体创建时间，缺失时采用文件修改日期。QuickTime 标准 UTC 时间按本机时区换算，旅行素材可能与拍摄地日期相差一天。AAE 和 XMP 优先跟随同目录同名图片的日期，编辑记录不参与实况播放。
- 扫描包含子目录。支持 HEIC、HEIF、JPEG、PNG、DNG、TIFF、WebP、AVIF、GIF、BMP、MOV、MP4、M4V、AVI、MKV、3GP、AAE、XMP。其他格式不纳入清单。目录联接、符号链接和重解析点会跳过。部分 RAW 或损坏文件无法预览。
- 对同大小候选比较 SHA-256，重复项保留第一组可选，已归档的内容默认跳过。同时识别同目录和分目录的实况文件，两个成员都匹配才能视为整组重复。重复判断在扫描时完成，手动拆分、改动目录后建议重新扫描。相同画面的转码版本不按重复文件处理。
- 同卷移动不需要额外一整份素材空间。复制和跨卷移动会检查目标空间，使用临时文件校验内容。不可覆盖已有文件。操作中请避免改写正在处理的文件或拔盘。关闭窗口会先请求停止，已完成的组仍保留。中断或写盘错误可能留下临时文件或部分副本，尤其在跨盘操作时请核对两边的内容。

## 撤销

选择原归档位置，点击「撤销归档」。只对可信的归档目录操作，先核对确认框里的位置。程序会读取最近未撤销批次，核对大小、修改时间、文件标识和 SHA-256。

- 复制批次及旧版记录将未改动的归档副本移到 `.liveshelf\撤销暂存\批次`，不会清空源文件夹。
- 移动批次按每个文件的原始路径和文件名恢复。请保留来源根目录，确保原磁盘可用。跨卷恢复会在归档盘暂存副本。
- 若文件被改动、丢失或原位置被不同内容占用，会跳过受影响的组，保留记录供处理冲突后重试。暂存仍占空间，不会自动清理空目录或批次记录。

## 运行环境与项目结构

Windows 11 x64。目录版自带 Python 运行时、PySide6、Pillow、pillow-heif 和 [ExifTool](https://exiftool.org/)。元数据组件来自 [exiftool-vendored.exe 13.69.0](https://www.npmjs.com/package/exiftool-vendored.exe/v/13.69.0)，相关许可和发行说明见 tools。视频预览优先使用 tools 中的 ffmpeg.exe，其次查找系统 PATH 里的 [FFmpeg](https://ffmpeg.org/)。缺少 FFmpeg 时仍能分类和复制。

源码项目里的 src 包含 catalog.py（扫描与配对）、archive.py（查重、归档与撤销）、import_page.py（导入页与归档设置）、browser.py（视图、排序和多选）、presentation.py（共享控件、素材模型与样式）、artwork.py（图标与导入页插画）、preview.py（图片与视频解码）和 liveshelf.py（桌面入口）。打包后的目录版不依赖 src。

## 从源码构建

在 Windows 上安装 Python 3.12 x64，在仓库根目录打开 PowerShell 7。首次构建时，先准备固定版本的 ExifTool 和随附的许可文件。下载内容保存在本地，Git 不会跟踪这些文件。

~~~powershell
$ErrorActionPreference = 'Stop'
$stage = New-Item -ItemType Directory -Path '.\build\metadata' -Force
$package = Join-Path $stage.FullName 'exiftool.tgz'
$url = 'https://registry.npmjs.org/exiftool-vendored.exe/-/exiftool-vendored.exe-13.69.0.tgz'
Invoke-WebRequest -Uri $url -OutFile $package
$expected = 'B8317E9229EB48911D2EAF2FE56ACAC3BDD9C51CD08413C7C3078A5BB01BB663'
if ((Get-FileHash -LiteralPath $package -Algorithm SHA256).Hash -ne $expected) {
    throw 'ExifTool 文件校验失败，请检查下载来源。'
}
tar.exe -xzf $package -C $stage.FullName
if ($LASTEXITCODE -ne 0) { throw 'ExifTool 解压失败。' }
$source = Join-Path $stage.FullName 'package'
Copy-Item -LiteralPath "$source\bin\exiftool.exe" -Destination '.\tools'
Copy-Item -LiteralPath "$source\bin\exiftool_files" -Destination '.\tools' -Recurse -Force
Copy-Item -LiteralPath "$source\LICENSE" -Destination '.\tools\exiftool-LICENSE.txt'
Copy-Item -LiteralPath "$source\README.md" -Destination '.\tools\exiftool-README.txt'
~~~

再安装 Python 依赖并打包。构建脚本会生成图标，最后输出新目录版的路径。运行该目录中的 `LiveShelf.exe`，分发时保留整个目录。

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\build.ps1 -Python .\.venv\Scripts\python.exe
~~~
