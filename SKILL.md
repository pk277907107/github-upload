---
name: github-upload
version: 1.0.0
author: xiaolongxia
updated: 2026-03-26
description: GitHub 仓库管理与文件上传工具 - 通过 GitHub API 操作仓库，无需 git 命令，适合网络受限或无 git 环境。用于创建仓库、上传文件/目录、删除文件、查看仓库内容等。
---

# GitHub Upload - API 仓库管理工具

通过 GitHub REST API 管理仓库和上传文件，无需安装 git，纯 HTTP 请求。

## 何时使用

- 需要上传文件/项目到 GitHub
- git push 被防火墙或网络限制
- 需要批量上传整个目录
- 创建新仓库并初始化
- 删除或更新仓库中的文件

## 前置条件

需要一个 **GitHub Personal Access Token (Classic)**：
1. 打开 https://github.com/settings/tokens/new
2. Note 随便填
3. Scopes 勾选 **`repo`**（完整仓库权限）
4. Generate → 复制 token（`ghp_` 开头）

## 使用方法

### 创建仓库

```bash
python scripts/github_upload.py --token ghp_xxx create-repo my-project -d "项目描述"
```

### 上传整个目录

```bash
python scripts/github_upload.py --token ghp_xxx --user pk277907107 upload-dir ./my-project --repo my-project
```

### 上传单个文件

```bash
python scripts/github_upload.py --token ghp_xxx --user pk277907107 upload --repo my-project --remote README.md --local ./README.md -m "Add README"
```

### 删除文件

```bash
python scripts/github_upload.py --token ghp_xxx --user pk277907107 delete --repo my-project --path old-file.txt -m "Remove old file"
```

### 列出仓库

```bash
python scripts/github_upload.py --token ghp_xxx list-repos
```

### 查看仓库文件

```bash
python scripts/github_upload.py --token ghp_xxx --user pk277907107 ls --repo my-project
python scripts/github_upload.py --token ghp_xxx --user pk277907107 ls --repo my-project --path scripts
```

## 命令速查

| 命令 | 说明 |
|------|------|
| `create-repo NAME` | 创建新仓库 |
| `upload-dir DIR --repo REPO` | 上传整个目录 |
| `upload --repo REPO --remote PATH --local FILE` | 上传单文件 |
| `delete --repo REPO --path PATH` | 删除文件 |
| `list-repos` | 列出所有仓库 |
| `ls --repo REPO` | 查看仓库目录 |

## 常用参数

| 参数 | 说明 |
|------|------|
| `--token`, `-t` | GitHub PAT（必填） |
| `--user`, `-u` | GitHub 用户名（可选，自动获取） |
| `--repo` | 目标仓库名 |
| `--branch` | 分支名（默认 main） |
| `-m`, `--message` | commit message |
| `--prefix` | 上传目录时的远程路径前缀 |
| `--exclude` | 排除的文件/目录 |
| `--private` | 创建私有仓库 |

## 工作流程示例

完整项目上传：

```bash
# 1. 创建仓库
python scripts/github_upload.py --token ghp_xxx create-repo web-search -d "多源搜索引擎"

# 2. 上传整个目录
python scripts/github_upload.py --token ghp_xxx --user pk277907107 upload-dir ./skills/web-search --repo web-search

# 3. 确认
python scripts/github_upload.py --token ghp_xxx --user pk277907107 ls --repo web-search
```

## 技术说明

- 纯 Python 标准库（urllib, json, base64）
- 无需安装 git
- 自动检测文件是否已存在（SHA），存在则更新
- 内置 API 限流保护（每次请求间隔 0.3s）
- 支持 UTF-8 中文文件名和内容

## 文件结构

```
github-upload/
├── SKILL.md
├── scripts/
│   └── github_upload.py
└── references/
```
