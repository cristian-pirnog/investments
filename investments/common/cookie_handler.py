"""This is a workaround for yfinance not """

from dataclasses import dataclass
from curl_cffi import requests

class Session(requests.Session):
    def __init__(self, curl = None, thread = None, use_thread_local_curl = True, **kwargs):
        super().__init__(curl, thread, use_thread_local_curl, **kwargs)

    def get(self, *args, **kwargs):
        response = super().get(*args, **kwargs)
        response.cookies = [Cookie(k, v) for k, v in dict(response.cookies).items()]
        return response

@dataclass
class Cookie():
    name: str
    value: str
