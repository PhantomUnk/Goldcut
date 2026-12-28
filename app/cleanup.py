import ctypes
import os
from ctypes import wintypes

FO_DELETE = 3
FOF_SILENT = 0x0004
FOF_NOCONFIRMATION = 0x0010
FOF_ALLOWUNDO = 0x0040
FOF_NOERRORUI = 0x0400


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.c_void_p),
        ("wFunc", wintypes.UINT),
        ("pFrom", ctypes.c_void_p),
        ("pTo", ctypes.c_void_p),
        ("fFlags", ctypes.c_uint16),
        ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p),
        ("lpszProgressTitle", ctypes.c_void_p),
    ]


def _recycle_one(path: str) -> int:
    shell32 = ctypes.windll.shell32
    shell32.SHFileOperationW.argtypes = [ctypes.POINTER(_SHFILEOPSTRUCTW)]
    shell32.SHFileOperationW.restype = ctypes.c_int
    buf = ctypes.create_unicode_buffer(str(path) + "\0")
    op = _SHFILEOPSTRUCTW()
    op.hwnd = None
    op.wFunc = FO_DELETE
    op.pFrom = ctypes.cast(buf, ctypes.c_void_p)
    op.pTo = None
    op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
    op.fAnyOperationsAborted = False
    op.hNameMappings = None
    op.lpszProgressTitle = None
    return int(shell32.SHFileOperationW(ctypes.byref(op)))


def recycle_files(paths_list: list) -> list:
    """Перемещает файлы в корзину Windows. Возвращает [{path, ok, error}]."""
    results = []
    for p in paths_list:
        if not os.path.exists(p):
            results.append({"path": p, "ok": True, "error": None})
            continue
        try:
            code = _recycle_one(p)
            ok = code == 0 and not os.path.exists(p)
            err = None
            if not ok:
                err = f"код ошибки {code}" if code else "файл остался на месте"
            results.append({"path": p, "ok": ok, "error": err})
        except Exception as e:
            results.append({"path": p, "ok": False, "error": str(e)})
    return results
