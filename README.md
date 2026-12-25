# 随笔视觉馆 · 互动贺卡与多图排布画册 (`suibi-gift-cards`)

[![Live Demo](https://img.shields.io/badge/Live_Demo-suibi--gift--cards.pages.dev-9a5b3c?style=flat-square)](https://suibi-gift-cards.pages.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-d69364?style=flat-square)](./LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/Frontend-Zero_Build_Vanilla_JS-2e6f5c?style=flat-square)](#项目结构)
[![Cloudflare Pages](https://img.shields.io/badge/Deploy-Cloudflare_Pages_+_KV-f38020?style=flat-square)](#部署到你自己的-cloudflare-pages推荐)

一个**零前端框架、零构建依赖、开箱即用**的互动视觉礼物网站：内置 **839 张全类型无水印视觉图库**、**3D 火漆拆信互动贺卡工坊**、**5 种版式多图排布画册展馆**，搭配 **Cloudflare Pages Functions + KV** 实现 **6 位极短短链、动态封面大图预览（含自传照片真实 OG）、密语暗号/定时拆封、收件人回音留言墙、3 套微信扫码邀请海报与纯前端合成柔和八音盒伴奏**。

> **English TL;DR:** Zero-dependency vanilla HTML/CSS/JS + Cloudflare Pages Functions interactive greeting card & curated multi-photo album platform featuring an 839-image gallery, 3D wax-seal envelope opening, inline back-side writing & handwritten signature pad, 5 album layouts, 6-char KV short links with dynamic OG images (including custom uploaded photos), passphrase/scheduled unlock gate, recipient echo wall, procedural WebAudio ambient music box, QR invitation poster PNG exports, and PWA support.

---

## 在线体验（Live Demo）

- **🖼 839 张全类型视觉素材总集**：https://suibi-gift-cards.pages.dev/
- **✉️ 万能互动贺卡工坊**：https://suibi-gift-cards.pages.dev/card.html
- **📚 多图排布画册工坊**：https://suibi-gift-cards.pages.dev/album.html

---

## 核心特性

### 1. 839 张全类型图库（`index.html`）
- 覆盖 **7 大视觉门类 · 75 个细分分区 · 7 主色系圆点 · 5 种画面质感**，支持多维实时组合筛选与秒搜。
- **双视图 + 深色展馆**：详情卡片视图 / 纯图画廊墙视图，暖纸画册 / 深色展馆主题一键切换。
- **6 套场景一键出画册**：生日仪式、治愈手账、国风新岁、动漫星海、东方雅韵、环游地标，点一下自动配好 6 图、版式、色调与伴奏进入画册工坊。
- **☑ 批量选图模式**：开启后连续点击图片按顺序编号勾选（1–16 张），底部浮条一键导入多图画册或收藏。
- **PWA 支持**：内置 `manifest.webmanifest` 与 `sw.js`，手机浏览器可直接「添加到主屏幕」。

### 2. 万能互动贺卡工坊（`card.html`）
- **所见即所得背面写字**：点击卡片翻面后直接在信纸上自由写标题、称呼、正文、落款与火漆印章字；支持书信左排 / 诗行居中 / 竖排古笺 3 种排版与 4 种信纸质感。
- **亲笔手写签名板**：支持鼠标与触控屏手写签名（墨黑 / 朱砂 / 鎏金），矢量采样自动印上信纸。
- **839 图库 + 本地照片自传**：任意挑图或拖拽/上传自己的合影自动 5:7 居中裁切，并支持 3D 悬停视差与动态粒子（樱瓣/飘雪/鎏金/星尘/萤火/爱心）。
- **3D 火漆信封拆封 + 柔和伴奏**：拆封顺滑展开并自动响起纯 WebAudio 合成的柔和八音盒/慢调/摇篮曲（零外部 MP3 文件）。
- **3 套微信封面邀请海报 PNG**：一键生成 **经典艺术卡 / 拍立得明信片 / 复古纪念票根** 3 套高清海报，内置零依赖纯前端生成的 6 位短链二维码（微信发图，长按直开）。

### 3. 多图排布画册工坊（`album.html`）
- **5 种画廊排布**：经典网格、杂志大小拼版、错落瀑布流、宝丽来拍立得、电影胶片长卷；支持 2–16 张图拖拽调序、行内注脚编辑与单图「📝 背后故事长注脚」。
- **画册精装开场封套**：点开短链先展示精装书封卡片与首图虚化背板，点击揭幕进入展墙。
- **手机端手势灯箱**：支持触控左右滑动切图与下滑关闭，并在大图下完整展示照片背后的故事。
- **多图拼图邀请海报 PNG & 离线单文件 HTML 导出**：断网双击也能逛展。

### 4. 仪式感与互动回响（Cloudflare KV + `assets/studio-kit.js`）
- **6 位极短短链 + 真实 OG 大图**：`POST /api/share` 持久化生成 `/s/xxxxxx`；`GET /s/<id>` 动态注入 `og:image` / `og:title` / `twitter:card`，即使是用户本地上传的自传照片也通过 `GET /api/og/<id>` 直出真实封面大图。
- **密语暗号 & 定时拆封**：支持设一句专属提示与暗号答案，或指定未来开启时刻（实时天/时/分/秒倒计时），到点/答对才解锁。
- **收件人回音留言墙**：`GET/POST /api/echo` 记录拆封浏览数、送心 `♥` 与回音贴纸留言；发送者重开同一条短链或点顶栏「📦 我的记录」即可随时看到对方有没有拆封和回信。
- **本地自动草稿箱**：编辑内容自动防抖暂存本机，误关页面重开可一键恢复。

---

## 快速开始

### 方式一：纯静态零配置试玩 / GitHub Pages（无需后端）

克隆仓库后用任意静态服务器即可直接运行（无 KV 时自动平滑回退纯前端长链、PNG 邀请海报与离线 HTML 导出）：

```bash
git clone https://github.com/mo-candy/suibi-gift-cards.git
cd suibi-gift-cards
python -m http.server 8788
# 浏览器打开 http://localhost:8788/
```

也可以直接在 GitHub 仓库的 **Settings → Pages** 中选择 `main` 分支根目录一键开启 GitHub Pages 托管。

### 方式二：部署到你自己的 Cloudflare Pages（推荐，解锁完整短链 + 真实 OG + 回音墙）

需本机安装 Node.js 20+ 与已登录的 Cloudflare 账号（Cloudflare Pages + KV 免费额度即可流畅运行）：

```bash
git clone https://github.com/mo-candy/suibi-gift-cards.git
cd suibi-gift-cards

# 1. 登录 Cloudflare 并创建 KV 命名空间
npx wrangler login
npx wrangler kv namespace create SUIBI_CARDS_KV

# 2. 复制配置模板并填入上一步返回的 KV namespace id
cp wrangler.example.toml wrangler.toml
# 编辑 wrangler.toml，把 <YOUR_KV_NAMESPACE_ID> 替换为真实 id

# 3. 本地全栈联调（含 /api/share、/api/echo、/api/og/<id>、/s/<id>）
npx wrangler pages dev . --port 8788

# 4. 一键纯净部署上线（可通过 CF_PAGES_PROJECT 指定你的项目名）
python deploy.py --no-build
```

> 首次部署完成后，请在 Cloudflare 控制台进入该 Pages 项目的 **Settings → Functions → KV namespace bindings**，将变量名 **`SHARES`** 绑定到你刚创建的 KV 命名空间（Production 与 Preview 均绑定一次即可永久生效）。

---

## 项目结构

```text
suibi-gift-cards/
├── index.html                  # 839 张全类型视觉素材总集（筛选、批量选图、场景套组、灯箱）
├── card.html                   # 3D 火漆互动贺卡工坊（正面封面、背面直写、签名板、3 套邀请海报）
├── album.html                  # 多图排布画册工坊（5 种版式、精装封套、故事长注脚、滑动灯箱）
├── manifest.webmanifest        # PWA 应用清单
├── sw.js                       # 轻量 Service Worker（仅缓存静态壳，不拦截 /api/* 与 /s/*）
├── _redirects                  # 兼容旧路径重定向规则
├── functions/
│   ├── api/
│   │   ├── share.js            # POST/GET /api/share —— 6 位短链读写
│   │   ├── echo.js             # POST/GET /api/echo  —— 拆封计数、送心与回音贴纸墙
│   │   └── og/[id].js          # GET /api/og/<id>    —— 自传照片真实 OG 封面大图接口
│   └── s/[id].js               # GET /s/<id>         —— 短链直出与动态 OG 元数据注入
├── assets/
│   ├── qr.js                   # 零依赖纯前端 ISO 18004 二维码生成模块
│   ├── studio-kit.js / .css    # 共用 WebAudio 伴奏、密语/定时门、回音墙、草稿与记录箱
│   ├── gallery-meta.json       # 839 张素材轻量索引
│   ├── full/*.webp             # 839 张 5:7 压缩高清图
│   ├── thumbs/*.webp           # 839 张缩略图
│   └── icon*.svg / .png        # PWA 图标
├── build-site.py               # 图库增量编码与首页生成脚本（替换/扩展素材时使用）
├── deploy.py                   # 跨平台一键纯净打包部署脚本
├── wrangler.example.toml       # Cloudflare Pages + KV 配置模板
├── package.json                # 快捷脚本定义
└── LICENSE                     # MIT 开源协议
```

---

## 协议与素材说明

- **项目代码**：采用 [MIT License](./LICENSE) 开源，欢迎自由使用、二开、部署与分享。
- **内置图库素材**：仓库内 `assets/full/` 与 `assets/thumbs/` 为个人创作整理的无水印 WebP 视觉合集（涵盖 CC0 博物馆藏品、Wikimedia Commons、Microsoft Fluent 3D Emoji、程序化纹理及 AI 生成插画等），供学习、演示与个人非商业心意分享使用；如需用于商业项目，请替换为自有版权素材并通过 `build-site.py` 重新生成索引。
