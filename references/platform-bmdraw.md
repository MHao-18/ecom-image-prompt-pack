# BmDraw 平台操作细节

> 平台地址：https://image.clawvp.com/#/generate
> 工作空间：「快刀剪乱」（文生图+图生图）、「丝缕缠流」
> 2026-12-02 实测

---

## 界面结构

| 区域 | 内容 |
|---|---|
| 模式 | radio：`文生图` / `图生图`（value 分别为 `TEXT_TO_IMAGE` / `IMAGE_TO_IMAGE`） |
| 参考图 | 「拖拽 / 粘贴」上传卡 + 「从图库选择」下拉（可选空间：仅自己） |
| 蒙版 | 可选，仅支持带透明区域的 PNG，可拖拽上传 |
| 主提示词 | textarea：描述画面的主体、场景、构图、色彩、材质和风格… |
| 负向提示词 | textarea：不想出现在画面中的元素，可留空 |
| 尺寸与张数 | 比例按钮组 → 分辨率下拉 → 张数（1/2/4 张） |
| 输出设置 | 质量（自动）、格式（JPEG）、背景（自动）、可见性（仅自己） |
| 任务名 | 留空时自动使用提示词前缀，128 字符上限 |
| 额度 | 页面底部显示「本期剩余 N / 300000 张」 |

**比例预设**：1:1、3:2、2:3、4:3、3:4、16:9、9:16、7:4、4:7、2:1、1:2
1:1 → 1024×1024

**计费**：一次 1 张任务会扣约 98 张额度。4 张出图 ≈ 98 额度，总额度 30 万张，足够跑完整套 + 大量重跑。

---

## 上传参考图（无 file input 的实现）

页面**没有 `input[type=file]`**，只有「拖拽 / 粘贴」卡片。走剪贴板 paste 事件：

```js
const bin = atob(dataB64);
const arr = new Uint8Array(bin.length);
for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
const file = new File([arr], "name.jpg", { type: "image/jpeg" });
const dt = new DataTransfer();
dt.items.add(file);
document.querySelector(".source-card--add")
  .dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
```

**注意**：只派发到 `.source-card--add`，派发到 `document.body` 会重复上传两张。派发后等 3 秒再读状态。

上传后图片进 OSS 图库，之后可从「从图库选择」直接勾选，无需重复上传。

**多参考图已验证支持**（产品图 + LOGO 图各一张同时挂着）。

---

## 出图流程

1. 切「图生图」模式
2. 传 2 张参考图（顺序：产品图、LOGO 图）
3. 填主提示词（锁定句 + 变更句 + LOGO 句）
4. 填负向提示词
5. 选比例（1:1 / 3:4）、张数（4 张）
6. 填任务名（如 `pdd-01-white`）
7. 点「开始生图」
8. 状态从「排队中」变成完成，右侧「最近生成」出现缩略图
9. 下载原图做 QA

**结果获取**：生成图的 OSS 路径形如
```
https://banmudianshang.oss-us-west-1.aliyuncs.com/generated/1/YYYY-MM-DD/<taskId>/<uuid>.jpg
```
直接 requests/urllib 带 UA 下载即可得到 1024×1024+ 原图。

**历史记录**：左侧「运行记录」页可查所有任务；失败记录会显示原因（如「上传失败: empty object bytes」）。

---

## 已知坑

| 现象 | 原因 | 对策 |
|---|---|---|
| 上传后出现两张相同缩略图 | paste 事件派发到了 body 和 add 卡两个目标 | 只派发到 `.source-card--add` |
| 角标点击无效 | 该区域需要 hover 展开，`.n-select` 是触发器 | 用 evaluate 直接 click 触发器 |
| 上传曾失败（empty object bytes） | 平台侧上传异常，非用户操作问题 | 重试即可，现已稳定 |
| 生成结果里包装字全无 | 负向提示词写了"文字/字母" | 改用"乱码文字/变形字母" |
| 生成结果产品变形 | 提示词里描述了产品细节 | 只写锁定句 |

---

## 备选平台

即梦、gpt-image-2、Nano Banana 等通用生图平台**没有参考图/蒙版语义差异**，本技能的三段式提示词同样适用，只需把「第二张参考图中的 LOGO」改成对应的参考图引用方式（即梦用垫图/参考图，gpt-image-2 用 image input）。
