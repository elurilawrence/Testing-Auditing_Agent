"""Keep one headed session; showing it never relaunches Chrome or loses login."""
import os

async def set_window(page, state):
    session=None
    try:
        session=await page.context.new_cdp_session(page)
        window=await session.send('Browser.getWindowForTarget')
        await session.send('Browser.setWindowBounds',{'windowId':window['windowId'],'bounds':{'windowState':state}})
        return True
    except Exception:
        return False
    finally:
        if session:
            try:await session.detach()
            except Exception:pass

async def background(audit,page):
    if audit.run.config.get('headless') or audit.run.config.get('show_browser',False):return
    if await set_window(page,'minimized'):return
    if os.name=='nt':
        # Fallback is limited to the browser descendants of this worker.
        try:
            import ctypes,psutil
            pids={p.pid for p in psutil.Process().children(recursive=True)}
            user=ctypes.windll.user32
            user.GetWindowThreadProcessId.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong)]
            user.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int]
            callback=ctypes.WINFUNCTYPE(ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p)
            @callback
            def minimize(hwnd,_):
                pid=ctypes.c_ulong();user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
                if pid.value in pids:user.ShowWindow(hwnd,6)
                return True
            user.EnumWindows.argtypes=[callback,ctypes.c_void_p];user.EnumWindows(minimize,None)
        except Exception:pass
