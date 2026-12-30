"""Runs main_v5.py under the app's own name and icon.

The launcher ends in `venv/bin/python`, a plain binary with no bundle, so macOS would show "python" in the menu
bar and a generic Dock icon. Before the Studio starts, this sets CFBundleName in the main bundle's info dictionary
and the application icon through the Objective-C runtime (ctypes only: no PyObjC dependency). Any failure here is
cosmetic, so it is ignored and the Studio starts anyway.
Usage (launcher.sh): python mac_identity.py ICON.icns main_v5.py [args…]   (cwd = the Studio's app/ folder)
"""
import os
import runpy
import sys


def set_identity(name, icon):
    import ctypes
    import ctypes.util
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    ctypes.cdll.LoadLibrary("/System/Library/Frameworks/AppKit.framework/AppKit")
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]

    def send(obj, sel, *args, argtypes=()):
        f = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, *argtypes)(
            ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value)
        return f(obj, objc.sel_registerName(sel), *args)

    def nsstring(s):
        return send(objc.objc_getClass(b"NSString"), b"stringWithUTF8String:", s.encode(), argtypes=(ctypes.c_char_p,))

    info = send(send(objc.objc_getClass(b"NSBundle"), b"mainBundle"), b"infoDictionary")
    for key in ("CFBundleName", "CFBundleDisplayName"):
        send(info, b"setObject:forKey:", nsstring(name), nsstring(key), argtypes=(ctypes.c_void_p, ctypes.c_void_p))
    if icon and os.path.exists(icon):
        img = send(send(objc.objc_getClass(b"NSImage"), b"alloc"), b"initWithContentsOfFile:", nsstring(icon),
                   argtypes=(ctypes.c_void_p,))
        app = send(objc.objc_getClass(b"NSApplication"), b"sharedApplication")
        if img:
            send(app, b"setApplicationIconImage:", img, argtypes=(ctypes.c_void_p,))


if __name__ == "__main__":
    icon, script = sys.argv[1], sys.argv[2]
    try:
        set_identity("Amrit Virasat", icon)
    except Exception as e:                      # cosmetic only
        print("mac_identity skipped:", e)
    sys.argv = [script] + sys.argv[3:]
    sys.path[0] = os.getcwd()                   # as if `python main_v5.py` was run in app/
    runpy.run_path(script, run_name="__main__")
