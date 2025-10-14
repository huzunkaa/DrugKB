# @Author : gaoqingshan
# @Time   : 2023/10/8 17:33
# @Email  : 519546702@qq.com
# @function: This class downloads TSV files from the bindingdb database

import configparser
import re
import io
import zipfile
import requests
import logging
from tqdm import tqdm
from urllib.parse import urljoin

BASE_URL = "https://www.bindingdb.org/rwd/bind/chemsearch/marvin/Download.jsp"  # BindingDB下载页面
FILE_PATTERN = r"BindingDB_All_\d{6}_tsv\.zip"  # 文件名模式：BindingDB_All_YYYYMM_tsv.zip


def get_latest_filename():
    """从BindingDB下载页面获取最新的文件名"""
    try:
        response = requests.get(BASE_URL, timeout=30)
        response.raise_for_status()

        # 查找所有匹配的文件名
        matches = re.findall(FILE_PATTERN, response.text)

        if not matches:
            logging.warning("未找到匹配的文件")
            return None
        # 按文件名中的日期排序，取最新的
        matches.sort(reverse=True)

        return matches[0]

    except Exception as e:
        logging.error(f"获取最新文件名失败: {str(e)}")
        return None


class BindingdbDownloader:
    def __init__(self,latest_filename):
        self.latest_filename = latest_filename
        self.cfgfile = "../Config/PharmRG.config"
        self.config = configparser.ConfigParser()
        self.config.read(self.cfgfile)


    def download_with_progress(self, url, dest_path):
        try:
            # Send the request and get the data
            response = requests.get(url, stream=True)
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            logging.error("Request failed: %s", e)
            return

        total_size = int(response.headers.get('content-length', 0))
        block_size = 1024  # 1 Kibibyte
        t = tqdm(total=total_size, unit='iB', unit_scale=True)

        with io.BytesIO() as file_stream:
            for data in response.iter_content(block_size):
                t.update(len(data))
                file_stream.write(data)
            t.close()

            file_stream.seek(0)
            with zipfile.ZipFile(file_stream) as zip_ref:
                zip_ref.extractall(dest_path)
            logging.info("The TSV file is saved")

    def download_from_config(self):
        url = self.config.get('bindingdb', 'source_url_1')
        download_url = urljoin(url,self.latest_filename)
        dest_path = self.config.get('bindingdb', 'data_path_1')
        self.download_with_progress(download_url, dest_path)

if __name__ == '__main__':
    latest_file = get_latest_filename()
    if not latest_file:
        logging.error('未获取到有效文件名，无法下载')
    else:
        downloader = BindingdbDownloader(latest_file)
        downloader.download_from_config()