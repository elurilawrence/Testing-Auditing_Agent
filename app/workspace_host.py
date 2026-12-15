"""Native-launch lifecycle for the same local workspace used by the source edition."""
from __future__ import annotations
import threading
from webserver import Server

class WorkspaceService:
    def __init__(self):
        # An OS-assigned port avoids opening another app already using 8899/8765.
        self.server=Server(0)
        self.url=f'http://127.0.0.1:{self.server.server_port}/'
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.2},daemon=True)
        self.closed=False
    def start(self):self.thread.start();return self.url
    def close(self):
        if self.closed:return
        self.closed=True
        if self.thread.is_alive():self.server.shutdown();self.thread.join(timeout=3)
        self.server.server_close()
