import os
import requests
import json
from github import Github
from datetime import datetime, timedelta

# --- 配置区 ---
# 这一步如果不设置环境变量，脚本会报错。下面会教你怎么设置。
TOKEN = os.getenv("GITHUB_TOKEN") 

# 你想扫描的目标仓库 (你可以随时加)
TARGET_REPOS = [
    "apache/dubbo",
    "alibaba/fastjson",
    "google/guava"
]

# 我们要找的“编译错误”关键词
COMPILATION_KEYWORDS = [
    "[ERROR] COMPILATION ERROR",
    "Compilation failure",
    "MojoFailureException",
    "javac failed"
]

def scan_repo(g, repo_name):
    print(f"[*] 正在扫描仓库: {repo_name}...")
    try:
        repo = g.get_repo(repo_name)
        # 扫描过去 24 小时的构建
        runs = repo.get_workflow_runs(status="failure")
        
        count = 0
        for run in runs:
            if count > 5: break # 测试时限制每个仓库只看前5个，省时间
            
            print(f"  -> 检查 Run ID: {run.id}")
            for job in run.jobs():
                if job.conclusion == "failure":
                    analyze_job_logs(repo, run, job)
            count += 1
    except Exception as e:
        print(f"[!] 扫描出错: {e}")

def analyze_job_logs(repo, run, job):
    headers = {"Authorization": f"token {TOKEN}"}
    try:
        # 下载日志
        response = requests.get(job.logs_url(), headers=headers)
        if response.status_code == 200:
            log_content = response.text
            # 过滤逻辑：只找包含关键词的日志
            if any(keyword in log_content for keyword in COMPILATION_KEYWORDS):
                print(f"    [恭喜!] 发现编译错误 Job: {job.id}")
                save_data(repo, run, job, log_content)
            else:
                print(f"    [跳过] 不是编译错误。")
    except Exception as e:
        print(f"    [!] 日志下载失败: {e}")

def save_data(repo, run, job, log_content):
    # 创建 dataset 文件夹结构
    output_dir = f"dataset/{repo.name.replace('/', '_')}/{run.id}"
    os.makedirs(output_dir, exist_ok=True)
    
    with open(f"{output_dir}/build.log", "w", encoding="utf-8") as f:
        f.write(log_content)
    
    metadata = {
        "repo": repo.full_name,
        "run_id": run.id,
        "url": run.html_url
    }
    with open(f"{output_dir}/metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=4)

if __name__ == "__main__":
    if not TOKEN:
        print("错误: 请设置 GITHUB_TOKEN 环境变量！")
        exit(1)
    
    g = Github(TOKEN)
    for repo in TARGET_REPOS:
        scan_repo(g, repo)