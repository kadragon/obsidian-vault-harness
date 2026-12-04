"""Retain a note's Windows owner, group, and discretionary access policy."""
from __future__ import annotations

import ctypes
from pathlib import Path

OWNER_GROUP_DACL = 0x00000007
DACL_PROTECTED = 0x1000
KEEP_DACL_PROTECTED = 0x80000000
KEEP_DACL_INHERITABLE = 0x20000000
INSUFFICIENT_BUFFER = 122


def copy_file_security(source: Path, target: Path) -> None:
    """Apply the source's access policy before the replacement gets any data."""
    from ctypes import wintypes

    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    get_security = advapi.GetFileSecurityW
    get_security.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    get_security.restype = wintypes.BOOL
    set_security = advapi.SetFileSecurityW
    set_security.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]
    set_security.restype = wintypes.BOOL
    get_control = advapi.GetSecurityDescriptorControl
    get_control.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(wintypes.WORD), ctypes.POINTER(wintypes.DWORD),
    ]
    get_control.restype = wintypes.BOOL

    size = wintypes.DWORD()
    get_security(str(source), OWNER_GROUP_DACL, None, 0, ctypes.byref(size))
    if ctypes.get_last_error() != INSUFFICIENT_BUFFER:
        raise ctypes.WinError(ctypes.get_last_error())
    descriptor = ctypes.create_string_buffer(size.value)
    if not get_security(str(source), OWNER_GROUP_DACL, descriptor, size, ctypes.byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())

    control = wintypes.WORD()
    revision = wintypes.DWORD()
    if not get_control(descriptor, ctypes.byref(control), ctypes.byref(revision)):
        raise ctypes.WinError(ctypes.get_last_error())
    inheritance = KEEP_DACL_PROTECTED if control.value & DACL_PROTECTED else KEEP_DACL_INHERITABLE
    if not set_security(str(target), OWNER_GROUP_DACL | inheritance, descriptor):
        raise ctypes.WinError(ctypes.get_last_error())
