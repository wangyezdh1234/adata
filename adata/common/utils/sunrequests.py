# -*- coding: utf-8 -*-
"""
代理:https://jahttp.zhimaruanjian.com/getapi/

@desc: adata 请求工具类
@author: 1nchaos
@time:2023/3/30
@log: 封装请求次数，增加频率限制功能
"""

import threading
import time

import requests
from adata.common.utils.rate_limiter import get_rate_limiter


class SunProxy(object):
    _data = {}
    _instance_lock = threading.Lock()

    def __init__(self):
        pass

    def __new__(cls, *args, **kwargs):
        if not hasattr(SunProxy, "_instance"):
            with SunProxy._instance_lock:
                if not hasattr(SunProxy, "_instance"):
                    SunProxy._instance = object.__new__(cls)

    @classmethod
    def set(cls, key, value):
        cls._data[key] = value

    @classmethod
    def get(cls, key):
        return cls._data.get(key)

    @classmethod
    def delete(cls, key):
        if key in cls._data:
            del cls._data[key]


class SunRequests(object):
    def __init__(self, sun_proxy: SunProxy = None, 
                 rate_limit: bool = True,
                 max_requests: int = 30,
                 time_window: float = 60) -> None:
        """
        :param sun_proxy: 代理配置
        :param rate_limit: 是否启用频率限制，默认True
        :param max_requests: 频率限制-最大请求数，默认30次/分钟
        :param time_window: 频率限制-时间窗口（秒），默认60秒
        """
        super().__init__()
        self.sun_proxy = sun_proxy
        self.rate_limit = rate_limit
        self.max_requests = max_requests
        self.time_window = time_window
        self._rate_limiter = get_rate_limiter()

    def request(self, method='get', url=None, times=3, retry_wait_time=1588, proxies=None, wait_time=None, **kwargs):
        """
        简单封装的请求，参考requests，增加循环次数和次数之间的等待时间
        :param proxies: 代理配置
        :param method: 请求方法： get；post
        :param url: url
        :param times: 次数，int
        :param retry_wait_time: 重试等待时间，毫秒
        :param wait_time: 等待时间：毫秒；表示每个请求的间隔时间，在请求之前等待sleep，主要用于防止请求太频繁的限制。
        :param kwargs: 其它 requests 参数，用法相同
        :return: res
        """
        # 0. 频率限制检查
        if self.rate_limit and url:
            domain = self._rate_limiter._get_domain(url)
            self._rate_limiter._wait_if_needed(domain, self.max_requests, self.time_window)
        
        # 1. 获取设置代理
        proxies = self.__get_proxies(proxies)
        # 2. 请求数据结果
        res = None
        for i in range(times):
            if wait_time:
                time.sleep(wait_time / 1000)
            res = requests.request(method=method, url=url, proxies=proxies, **kwargs)
            if res.status_code in (200, 404):
                return res
            time.sleep(retry_wait_time / 1000)
            if i == times - 1:
                return res
        return res

    def __get_proxies(self, proxies):
        """
        获取代理配置
        """
        if proxies is None:
            proxies = {}
        is_proxy = SunProxy.get('is_proxy')
        ip = SunProxy.get('ip')
        proxy_url = SunProxy.get('proxy_url')
        if not ip and is_proxy and proxy_url:
            ip = requests.get(url=proxy_url).text.replace('\r\n', '') \
                .replace('\r', '').replace('\n', '').replace('\t', '')
        if is_proxy and ip:
            proxies = {'https': f"http://{ip}", 'http': f"http://{ip}"}
        return proxies


# 默认实例（启用频率限制）
sun_requests = SunRequests(rate_limit=True, max_requests=30, time_window=60)

# 高频实例（限制较宽松，用于限制较少的数据源）
sun_requests_fast = SunRequests(rate_limit=True, max_requests=50, time_window=60)

# 低频实例（限制较严格，用于限制较多的数据源）
sun_requests_slow = SunRequests(rate_limit=True, max_requests=20, time_window=60)
