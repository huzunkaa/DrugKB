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
    def __init__(self, config):
        self.config = config
        self.downloadKit = DownloadKit()

    def extract_tar_gz(self, tar_path: Path):
        with tarfile.open(tar_path, 'r:gz') as tar_ref:
            tar_ref.extractall(tar_path.parent)

    def start(self):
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