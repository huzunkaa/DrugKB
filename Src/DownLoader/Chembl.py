#!/usr/bin/python3
# -*- coding: utf-8 -*-
# @Time    : 2025/10/15
# @Author  : huzunkai
# @Software: PyCharm
import shutil
import threading
from pathlib import Path
from DownloadKit import DownloadKit
from PharmRG.Src.Tool.Parser.ConfigParser import ConfigParser
import configparser
import tarfile
import requests
import re
import logging
from bs4 import BeautifulSoup


def extract_all_text(url):
    """获取网页所有文本内容"""
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        return soup.get_text()
    except requests.exceptions.RequestException as e:
        return f"请求错误: {str(e)}"
    except Exception as e:
        return f"处理错误: {str(e)}"


def find_max_chembl(text):
    """从文本中找到带有chembl_且数字最大的字符串"""
    # 正则匹配: 查找所有chembl_后面跟数字的模式
    pattern = r'chembl_(\d+)'
    matches = re.findall(pattern, text)

    if not matches:
        return "未找到符合条件的chembl_字符串"

    # 找到最大的数字
    max_num = max(map(int, matches))
    # 返回完整格式
    return f"chembl_{max_num}"




class ChEMBLDownloader:
    """
        ChEMBL数据库下载器类，用于从配置的URL下载数据文件、解压并处理文件，最终获取目标数据

        主要功能：
        - 多线程下载指定URL的文件
        - 解压下载的tar.gz压缩文件
        - 提取并移动目标数据文件，清理临时文件
        """
    def __init__(self, config):
        """
                初始化ChEMBLDownloader实例

                参数：
                    config: 配置对象，包含下载链接、保存路径等配置信息（如source_url_1, data_path_1等）
                """
        self.config = config
        self.downloadKit = DownloadKit()

    def extract_tar_gz(self, tar_path: Path):
        """
                解压tar.gz格式的压缩文件到其所在的目录

                参数：
                    tar_path: Path对象，指向需要解压的tar.gz文件路径
                """
        # 以读模式打开tar.gz文件，解压全部内容到该文件的父目录
        with tarfile.open(tar_path, 'r:gz') as tar_ref:
            tar_ref.extractall(tar_path.parent)

    def start(self):
        """
                启动下载流程的主方法：
                1. 从配置中获取所有下载链接和对应保存路径
                2. 多线程下载文件
                3. 解压所有下载的压缩文件
                4. 提取目标数据文件并清理临时文件
                """
        # 从配置中获取下载链接列表：
        # 根据source_url_num配置的数量，读取source_url_1, source_url_2...source_url_n
        urls = [self.config.get(f'source_url_{i}') for i in range(1, int(self.config.get('source_url_num')) + 1)]
        data_paths = [Path(self.config.get(f'data_path_{i}')) for i in range(1, int(self.config.get('data_path_num')) + 1)]
        # overwrite the file if exists
        threads = [threading.Thread(target= lambda url, save_path: self.downloadKit.add(url, save_path, file_exists='o').wait(show=True), args=(url, save_path))
                   for url, save_path in zip(urls, data_paths)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        for data_path in data_paths:
            for f in list(data_path.rglob('*')):
                self.extract_tar_gz(f)
                chembl_version = "_".join(f.stem.split("_")[:-1])
                chembl_mysql = f"{chembl_version}_mysql"
                shutil.move(f.parent / chembl_version / chembl_mysql / f"{chembl_mysql}.dmp", f.parent)
                # clean tmp file
                shutil.rmtree(f.parent / chembl_version)
                f.unlink()




if __name__ == '__main__':
    #########用来检测数据库是否有更新#############
    url = "https://ftp.ebi.ac.uk/pub/databases/chembl/ChEMBLdb/releases/"
    # 获取网页文本
    webpage_text = extract_all_text(url)
    # 检查是否获取文本成功
    if webpage_text.startswith(("请求错误", "处理错误")):
        print(webpage_text)
    else:
        # 查找最大数字的chembl_字符串
        result = find_max_chembl(webpage_text)

    config = configparser.ConfigParser()
    config.read('../Config/PharmRG.config')
    pattern = r'chembl_(\d+)'  # 用于匹配最新的数据名称的正则表达式。
    new_url = re.sub(pattern, result, config['chembl']['source_url_1'])
    config['chembl']['source_url_1'] = new_url
    config['chembl']['mysql_db_name'] = result
    with open('../Config/PharmRG.config', 'w') as configfile:
        config.write(configfile)
    ###############################################


    cfg = "../Config/PharmRG.config"
    config = ConfigParser(cfg)
    config.set_section("chembl")
    ChEMBLDownloader(config).start()