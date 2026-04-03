# -*- coding: utf-8 -*-
"""
频率限制器 - 按域名控制请求频率
默认每分钟30次请求，可通过装饰器参数自定义

@desc: 防止请求过快被封IP
@author: assistant
@time: 2024
"""

import time
import functools
from collections import defaultdict
from urllib.parse import urlparse
from typing import Optional, Callable


class RateLimiter:
    """
    频率限制器 - 按域名控制请求频率
    默认每分钟30次请求，可通过装饰器参数自定义
    """
    
    def __init__(self):
        # 存储每个域名的请求时间戳列表 {domain: [timestamp1, timestamp2, ...]}
        self._request_history = defaultdict(list)
        # 默认限制：每分钟30次
        self._default_max_requests = 30
        self._default_time_window = 60  # 秒
    
    def _get_domain(self, url: str) -> str:
        """从URL中提取域名"""
        parsed = urlparse(url)
        return parsed.netloc or parsed.path.split('/')[0]
    
    def _clean_old_requests(self, domain: str, time_window: float):
        """清理过期的请求记录"""
        current_time = time.time()
        cutoff_time = current_time - time_window
        self._request_history[domain] = [
            ts for ts in self._request_history[domain] 
            if ts > cutoff_time
        ]
    
    def _wait_if_needed(self, domain: str, max_requests: int, time_window: float):
        """检查频率限制，必要时等待"""
        self._clean_old_requests(domain, time_window)
        
        request_times = self._request_history[domain]
        
        if len(request_times) >= max_requests:
            # 需要等待，计算等待时间
            current_time = time.time()
            oldest_request = request_times[0]
            wait_time = (oldest_request + time_window) - current_time
            
            if wait_time > 0:
                time.sleep(wait_time)
                # 等待后再次清理
                self._clean_old_requests(domain, time_window)
        
        # 记录当前请求时间
        self._request_history[domain].append(time.time())
    
    def limit(
        self, 
        max_requests: Optional[int] = None, 
        time_window: Optional[float] = None,
        url_arg: str = 'url',
        url_pos: int = 0
    ):
        """
        频率限制装饰器
        
        Args:
            max_requests: 时间窗口内最大请求数，默认30
            time_window: 时间窗口（秒），默认60
            url_arg: URL参数名（如果是关键字参数）
            url_pos: URL参数位置（如果是位置参数）
        """
        max_req = max_requests or self._default_max_requests
        time_win = time_window or self._default_time_window
        
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # 尝试从参数中获取URL
                url = None
                
                # 1. 尝试从位置参数获取
                if len(args) > url_pos:
                    url = args[url_pos]
                
                # 2. 尝试从关键字参数获取
                if url is None and url_arg in kwargs:
                    url = kwargs[url_arg]
                
                # 3. 如果都没有，尝试从self/cls中获取base_url（针对类方法）
                if url is None and args:
                    instance = args[0]
                    if hasattr(instance, 'base_url'):
                        url = instance.base_url
                    elif hasattr(instance, 'url'):
                        url = instance.url
                
                if url:
                    domain = self._get_domain(url)
                    self._wait_if_needed(domain, max_req, time_win)
                
                return func(*args, **kwargs)
            
            # 保存原始函数引用，方便需要时绕过限制
            wrapper._original_func = func
            wrapper._rate_limiter = self
            
            return wrapper
        return decorator


# 全局频率限制器实例
_global_rate_limiter = RateLimiter()


def rate_limit(
    max_requests: Optional[int] = None, 
    time_window: Optional[float] = None,
    url_arg: str = 'url',
    url_pos: int = 0
):
    """
    便捷函数：使用全局频率限制器
    
    用法：
        @rate_limit()  # 默认每分钟30次
        def fetch_data(url):
            return requests.get(url)
        
        @rate_limit(max_requests=10, time_window=60)  # 每分钟10次
        def fetch_data(url):
            return requests.get(url)
    """
    return _global_rate_limiter.limit(max_requests, time_window, url_arg, url_pos)


def get_rate_limiter() -> RateLimiter:
    """获取全局频率限制器实例"""
    return _global_rate_limiter
