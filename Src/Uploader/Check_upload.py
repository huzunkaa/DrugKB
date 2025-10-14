import requests
import json
import os
from datetime import datetime
from typing import Optional, Dict, Any

# --- 全局配置 ---

# UniProt 数据库的下载链接
# 注意：该URL必须是支持 HEAD 请求和 Last-Modified/Content-Length 响应头的。
UNIPROT_SOURCE_URL = 'https://ftp.uniprot.org/pub/databases/uniprot/current_release/knowledgebase/complete/uniprot_sprot.xml.gz'

# 其他数据库的名称和对应的URL
# ！！！重要提示！！！：
# 这些URL是示例，它们**必须**指向可以获取到版本信息的稳定资源，并且服务器**必须**
# 支持 HEAD 请求并返回 'Last-Modified' 或 'Content-Length'。
# 请根据实际的数据库下载或版本检查机制替换这些URL。
OTHER_DBS = {
    # DrugBank 提供了 XML 下载的 FTP 链接，HEAD 请求应能获取信息。
    'DrugBank': 'https://ftp.drugbank.ca/releases/latest/full_database/full_database.xml.zip',
    # KEGG 的数据通常通过 API 或其 FTP 站点获取。此处使用 KEGG GENOME FTP 目录作为示例。
    'KEGG': 'https://rest.kegg.jp/list/pathway',  # 示例使用 KEGG API，HEAD 请求可能不返回版本信息，需修改为文件下载链接
    # Ensembl 核心数据库的 FTP 链接，HEAD 请求应能获取信息。
    'Ensembl': 'https://ftp.ensembl.org/pub/release-112/fasta/homo_sapiens/cds/Homo_sapiens.GRCh38.cds.all.fa.gz',
    # bindingDB 提供的 SDF 文件下载链接，HEAD 请求应能获取信息。
    'bindingDB': 'https://www.bindingdb.org/rwd/bind/downloads/BindingDB_All_202510_tsv.zip'
}

# 用于保存所有数据库本地状态的文件名
DBS_STATE_FILE = 'databases_state.json'


# --- 辅助函数：与原代码一致，但更通用化 ---

def get_latest_file_info(url: str) -> Optional[Dict[str, Optional[str]]]:
    """
    通过发送 HEAD 请求获取文件的 Last-Modified 和 Content-Length。

    Args:
        url (str): 文件的 URL。

    Returns:
        dict: 包含 'last_modified' 和 'content_length' 的字典，如果请求失败则返回 None。
    """
    try:
        # 针对部分FTP/HTTP服务器，需要User-Agent
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.head(url, timeout=15, headers=headers)
        response.raise_for_status()  # 如果状态码不是200，则抛出HTTPError异常

        info = {
            'last_modified': response.headers.get('Last-Modified'),
            'content_length': response.headers.get('Content-Length')
        }
        return info
    except requests.exceptions.RequestException as e:
        print(f"  [ERROR] Error fetching HEAD info for {url}: {e}")
        return None


def load_state(filename: str) -> Dict[str, Any]:
    """从本地文件加载上一次的检查状态，返回一个字典。"""
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                print(f"  [WARNING] State file {filename} is corrupted. Starting with an empty state.")
                return {}
    return {}


def save_state(filename: str, state: Dict[str, Any]):
    """将当前所有状态保存到本地文件。"""
    # 格式化输出，方便查看
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=4)


# --- 核心检查逻辑：修改和新增部分 ---

def check_single_database(db_name: str, url: str, current_state: Dict[str, Any]):
    """检查单个数据库的更新状态并更新状态字典。"""
    print(f"\n--- Checking {db_name} ({url}) ---")

    # 1. 获取服务器上的最新文件信息
    latest_info = get_latest_file_info(url)

    if not latest_info:
        print(f"  [FAIL] Failed to get latest info for {db_name} from server.")
        return False

    # 2. 获取本地保存的旧信息
    local_info = current_state.get(db_name, {'last_modified': None, 'content_length': None})

    # 3. 比较新旧信息
    is_updated = (
            latest_info['last_modified'] != local_info.get('last_modified') or
            latest_info['content_length'] != local_info.get('content_length')
    )

    # 4. 更新状态并报告
    current_state[db_name] = latest_info  # 无论是否更新，都更新为最新信息

    if is_updated:
        print(f"  [🎉 UPDATE] {db_name} database has been updated!")
        # 报告更新信息...
        return True
    else:
        print(f"  [OK] {db_name} is up-to-date.")
        return False


def check_all_databases():
    """
    检查所有数据库（UniProt 和其他）是否已更新。
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Starting database update check...")

    # 1. 加载所有数据库的本地状态
    all_dbs_state = load_state(DBS_STATE_FILE)

    updated_count = 0

    # 2. 检查 UniProt
    if check_single_database('UniProt', UNIPROT_SOURCE_URL, all_dbs_state):
        updated_count += 1

    # 3. 检查其他数据库
    for db_name, url in OTHER_DBS.items():
        if check_single_database(db_name, url, all_dbs_state):
            updated_count += 1

    # 4. 保存最新的状态
    save_state(DBS_STATE_FILE, all_dbs_state)
    print(f"\n--- State saved to {DBS_STATE_FILE} ---")

    if updated_count > 0:
        print(f"✅ Total of {updated_count} database(s) were found to be updated.")
        # 在这里可以添加整体的更新/下载/通知逻辑
    else:
        print("✅ All databases are up-to-date.")


if __name__ == '__main__':
    check_all_databases()