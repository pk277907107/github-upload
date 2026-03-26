#!/usr/bin/env python3
"""
GitHub Upload - 通过 GitHub API 管理仓库和上传文件
无需 git 命令，纯 HTTP API 操作，适合网络受限环境
"""

import sys
import os
import json
import base64
import urllib.parse
import urllib.request
import time
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')


class GitHubClient:
    """GitHub API 客户端"""

    def __init__(self, token: str, username: str = None):
        self.token = token
        self.base = "https://api.github.com"
        self.username = username or self._get_username()

    def _headers(self, extra: dict = None) -> dict:
        h = {
            "Authorization": f"token {self.token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "GitHubUpload/1.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if extra:
            h.update(extra)
        return h

    def _request(self, method: str, url: str, data: dict = None, timeout: int = 30) -> dict:
        """发送 API 请求"""
        body = json.dumps(data).encode("utf-8") if data else None
        req = urllib.request.Request(url, data=body, headers=self._headers({
            "Content-Type": "application/json"
        }), method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="ignore")
            raise Exception(f"GitHub API {e.code}: {error_body}")

    def _get_username(self) -> str:
        """获取当前用户名"""
        data = self._request("GET", f"{self.base}/user")
        return data["login"]

    # ═══════════════════════════════════════════
    # 仓库操作
    # ═══════════════════════════════════════════

    def create_repo(self, name: str, description: str = "", private: bool = False, auto_init: bool = False) -> dict:
        """创建仓库"""
        return self._request("POST", f"{self.base}/user/repos", {
            "name": name,
            "description": description,
            "private": private,
            "auto_init": auto_init,
        })

    def get_repo(self, repo: str) -> dict:
        """获取仓库信息"""
        return self._request("GET", f"{self.base}/repos/{self.username}/{repo}")

    def list_repos(self, per_page: int = 30) -> list:
        """列出仓库"""
        return self._request("GET", f"{self.base}/user/repos?per_page={per_page}&sort=updated")

    # ═══════════════════════════════════════════
    # 文件操作
    # ═══════════════════════════════════════════

    def get_file(self, repo: str, path: str, branch: str = "main") -> dict:
        """获取文件信息（含 SHA，用于更新/删除）"""
        url = f"{self.base}/repos/{self.username}/{repo}/contents/{urllib.parse.quote(path)}"
        url += f"?ref={branch}"
        return self._request("GET", url)

    def upload_file(self, repo: str, path: str, content: str, message: str, branch: str = "main") -> dict:
        """上传或更新单个文件"""
        # 检查文件是否已存在（获取 SHA 用于更新）
        sha = None
        try:
            existing = self.get_file(repo, path, branch)
            sha = existing.get("sha")
        except:
            pass

        encoded = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        data = {
            "message": message,
            "content": encoded,
            "branch": branch,
        }
        if sha:
            data["sha"] = sha

        url = f"{self.base}/repos/{self.username}/{repo}/contents/{urllib.parse.quote(path)}"
        return self._request("PUT", url, data)

    def delete_file(self, repo: str, path: str, message: str, branch: str = "main") -> dict:
        """删除文件"""
        info = self.get_file(repo, path, branch)
        url = f"{self.base}/repos/{self.username}/{repo}/contents/{urllib.parse.quote(path)}"
        return self._request("DELETE", url, {
            "message": message,
            "sha": info["sha"],
            "branch": branch,
        })

    def list_contents(self, repo: str, path: str = "", branch: str = "main") -> list:
        """列出目录内容"""
        url = f"{self.base}/repos/{self.username}/{repo}/contents/{urllib.parse.quote(path)}?ref={branch}"
        return self._request("GET", url)

    # ═══════════════════════════════════════════
    # 批量上传
    # ═══════════════════════════════════════════

    def upload_directory(self, repo: str, local_dir: str, remote_prefix: str = "",
                        message: str = None, branch: str = "main",
                        exclude: list = None) -> list:
        """批量上传整个目录"""
        local_dir = os.path.abspath(local_dir)
        if not os.path.isdir(local_dir):
            raise FileNotFoundError(f"目录不存在: {local_dir}")

        exclude = exclude or [".git", "__pycache__", ".pyc", ".DS_Store", "node_modules"]
        if not message:
            message = f"Upload {os.path.basename(local_dir)}"

        results = []
        for root, dirs, files in os.walk(local_dir):
            # 排除不需要的目录
            dirs[:] = [d for d in dirs if d not in exclude]

            for filename in files:
                # 排除不需要的文件
                if any(filename.endswith(ext) for ext in exclude if ext.startswith(".")):
                    continue

                local_path = os.path.join(root, filename)
                rel_path = os.path.relpath(local_path, local_dir).replace("\\", "/")
                remote_path = f"{remote_prefix}/{rel_path}" if remote_prefix else rel_path

                try:
                    with open(local_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    result = self.upload_file(repo, remote_path, content, message, branch)
                    print(f"  ✅ {remote_path}")
                    results.append({"path": remote_path, "status": "ok"})
                except Exception as e:
                    print(f"  ❌ {remote_path}: {e}")
                    results.append({"path": remote_path, "status": "error", "error": str(e)})

                # 避免 API 限流
                time.sleep(0.3)

        return results

    def upload_files(self, repo: str, files: dict, message: str, branch: str = "main") -> list:
        """批量上传指定文件
        files: {remote_path: local_path_or_content}
        """
        results = []
        for remote_path, local_or_content in files.items():
            try:
                # 判断是文件路径还是直接内容
                if os.path.isfile(local_or_content):
                    with open(local_or_content, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                else:
                    content = local_or_content

                result = self.upload_file(repo, remote_path, content, message, branch)
                print(f"  ✅ {remote_path}")
                results.append({"path": remote_path, "status": "ok"})
            except Exception as e:
                print(f"  ❌ {remote_path}: {e}")
                results.append({"path": remote_path, "status": "error", "error": str(e)})
            time.sleep(0.3)

        return results


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="GitHub Upload - API 文件上传工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 创建仓库
  %(prog)s --token ghp_xxx create-repo my-project -d "我的项目"

  # 上传整个目录
  %(prog)s --token ghp_xxx --user pk277907107 upload-dir ./my-project --repo my-project

  # 上传单个文件
  %(prog)s --token ghp_xxx --user pk277907107 upload --repo my-project --remote README.md --local ./README.md -m "Add README"

  # 列出仓库
  %(prog)s --token ghp_xxx list-repos

  # 查看仓库内容
  %(prog)s --token ghp_xxx --user pk277907107 ls --repo my-project
        """
    )

    parser.add_argument("--token", "-t", required=True, help="GitHub Personal Access Token")
    parser.add_argument("--user", "-u", help="GitHub 用户名 (不填自动获取)")

    sub = parser.add_subparsers(dest="command", help="命令")

    # create-repo
    p = sub.add_parser("create-repo", help="创建新仓库")
    p.add_argument("name", help="仓库名")
    p.add_argument("-d", "--description", default="", help="描述")
    p.add_argument("--private", action="store_true", help="私有仓库")

    # upload-dir
    p = sub.add_parser("upload-dir", help="上传整个目录")
    p.add_argument("dir", help="本地目录路径")
    p.add_argument("--repo", required=True, help="目标仓库名")
    p.add_argument("--prefix", default="", help="远程路径前缀")
    p.add_argument("-m", "--message", default=None, help="commit message")
    p.add_argument("--branch", default="main", help="分支名")
    p.add_argument("--exclude", nargs="*", default=None, help="排除的文件/目录")

    # upload (单文件)
    p = sub.add_parser("upload", help="上传单个文件")
    p.add_argument("--repo", required=True, help="目标仓库名")
    p.add_argument("--remote", required=True, help="远程文件路径")
    p.add_argument("--local", required=True, help="本地文件路径")
    p.add_argument("-m", "--message", default="Update file", help="commit message")
    p.add_argument("--branch", default="main", help="分支名")

    # delete
    p = sub.add_parser("delete", help="删除文件")
    p.add_argument("--repo", required=True, help="目标仓库名")
    p.add_argument("--path", required=True, help="远程文件路径")
    p.add_argument("-m", "--message", default="Delete file", help="commit message")
    p.add_argument("--branch", default="main", help="分支名")

    # list-repos
    sub.add_parser("list-repos", help="列出仓库")

    # ls
    p = sub.add_parser("ls", help="查看仓库文件")
    p.add_argument("--repo", required=True, help="目标仓库名")
    p.add_argument("--path", default="", help="远程路径")
    p.add_argument("--branch", default="main", help="分支名")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    client = GitHubClient(args.token, args.user)

    if args.command == "create-repo":
        result = client.create_repo(args.name, args.description, args.private)
        print(f"仓库已创建: {result['html_url']}")

    elif args.command == "upload-dir":
        print(f"上传目录: {args.dir} -> {args.repo}")
        results = client.upload_directory(
            args.repo, args.dir, args.prefix, args.message, args.branch, args.exclude
        )
        ok = sum(1 for r in results if r["status"] == "ok")
        fail = sum(1 for r in results if r["status"] == "error")
        print(f"\n完成: {ok} 成功, {fail} 失败")

    elif args.command == "upload":
        print(f"上传: {args.local} -> {args.repo}/{args.remote}")
        results = client.upload_files(
            args.repo, {args.remote: args.local}, args.message, args.branch
        )
        if results and results[0]["status"] == "ok":
            print("上传成功!")

    elif args.command == "delete":
        client.delete_file(args.repo, args.path, args.message, args.branch)
        print(f"已删除: {args.path}")

    elif args.command == "list-repos":
        repos = client.list_repos()
        for r in repos:
            vis = "private" if r["private"] else "public"
            print(f"  {r['name']:30s} [{vis}] {r.get('description', '')[:50]}")

    elif args.command == "ls":
        items = client.list_contents(args.repo, args.path, args.branch)
        for item in sorted(items, key=lambda x: (x["type"], x["name"])):
            icon = "📁" if item["type"] == "dir" else "📄"
            print(f"  {icon} {item['name']}")


if __name__ == "__main__":
    main()
