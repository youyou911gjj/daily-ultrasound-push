# 超声前沿文献日报 - GitHub Actions 自动推送

每天北京时间 **08:00** 自动从 PubMed 检索最新文献，翻译为中文，通过 Server酱 推送到微信服务号。

## 推送格式（v2 升级版）

```
## 【超声+神经调控】

### 1. Full English Title of the Paper（完整中文译题）

**期刊**：Journal Name（IF: X.X）
**DOI**：[点击查看](https://doi.org/...)
**PubMed**：[点击查看](https://pubmed.ncbi.nlm.nih.gov/...)

**摘要**：完整中文摘要，由 MyMemory API 自动翻译自英文原文...

---
```

v2 相比 v1 的升级：
- ✅ 英文原标题 + 中文译题
- ✅ 完整中文摘要（EFetch 获取英文摘要，MyMemory API 翻译）
- ✅ 格式与手工整理版完全一致

## 文件结构

```
daily-ultrasound-push/
├── .github/
│   └── workflows/
│       └── daily-push.yml   ← GitHub Actions 调度文件
├── push_sct.py              ← 主脚本（v2 带摘要翻译）
├── test_format.py           ← 本地格式测试脚本
├── requirements.txt         ← 依赖（仅标准库，无需安装）
└── README.md
```

## 上传步骤（5步）

### 第1步：在 GitHub 新建仓库
1. 打开 https://github.com/new
2. 仓库名填 `daily-ultrasound-push`（私有仓库即可）
3. 不要勾选「Initialize this repository」，直接创建

### 第2步：上传文件
**方法A（网页拖拽，推荐）**：
1. 进入仓库页面，点击「uploading an existing file」
2. 将 `daily-ultrasound-push/` 文件夹内的所有文件拖入（**注意：`.github` 是隐藏目录，需要单独操作**）
3. 先上传 `push_sct.py`、`requirements.txt`、`README.md`、`test_format.py`

**上传 `.github/workflows/daily-push.yml`（关键步骤）**：
1. 在仓库页面点击「Add file」→「Create new file」
2. 文件名输入：`.github/workflows/daily-push.yml`（GitHub 会自动创建目录层级）
3. 把 `daily-push.yml` 的内容粘贴进去，提交

### 第3步：设置 Secret
1. 进入仓库 → Settings → Secrets and variables → Actions
2. 点击「New repository secret」
3. Name：`SCT_SENDKEY`
4. Secret：`SCT327642TKcrfobwt7HeAoWjCgmEcTjPv`

### 第4步：手动测试一次
1. 进入仓库 → Actions
2. 找到「Daily Ultrasound Literature Push」
3. 点击「Run workflow」→「Run workflow」
4. 等待约 2-3 分钟（翻译需要时间），查看运行日志
5. 确认微信收到推送

### 第5步：验证定时任务
- 每天北京时间 08:00 自动运行，无需电脑开机
- 可在 Actions 页面查看每次运行历史和日志
- 推送内容会保存为 Artifact（`literature_push_YYYY-MM-DD.md`），可下载查看

## 本地测试

不需要 GitHub，可以本地测试格式效果：

```bash
# 只测试格式（不推送到 Server酱）
python test_format.py

# 完整运行（需要设置环境变量）
set SCT_SENDKEY=你的SendKey
python push_sct.py
```

## 翻译说明

使用 [MyMemory](https://mymemory.translated.net/) 免费翻译 API：
- 每天免费额度：50,000 字符
- 每次推送约消耗：2,000-4,000 字符（10篇文献 × 平均摘要长度）
- **完全够用**，无需注册或付费

## 检索关键词

| 分类 | PubMed 检索式 |
|------|--------------|
| 超声+神经调控 | `ultrasound AND neuromodulation` |
| 超声+心脏 | `ultrasound AND (heart OR cardiac)` |

检索范围：近 180 天，按发布日期降序，每类取影响因子最高的前5篇。

## 常见问题

**Q: 每天几点推送？**  
A: 北京时间 08:00（UTC 00:00）

**Q: 翻译质量不好怎么办？**  
A: MyMemory 是机器翻译，质量约等于 Google 翻译。如需更高质量，可以在 push_sct.py 中换用 DeepL API（需付费）或 百度翻译 API（每月200万字免费）。

**Q: GitHub Actions 运行失败了怎么查？**  
A: 进入 Actions 页面 → 点击失败的运行记录 → 展开各步骤查看日志。

**Q: SendKey 泄露了怎么办？**  
A: 登录 Server酱 → 账号设置 → 重新生成 SendKey，再更新 GitHub Secret。
