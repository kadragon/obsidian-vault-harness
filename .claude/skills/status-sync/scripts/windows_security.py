"""Retain a note's Windows owner, group, and discretionary access policy."""
from __future__ import annotations

import ctypes
from pathlib import Path

OWNER = 0x00000001
GROUP = 0x00000002
DACL = 0x00000004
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
    equal_sid = advapi.EqualSid
    equal_sid.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    equal_sid.restype = wintypes.BOOL

    def read_descriptor(path: Path, fields: int):
        size = wintypes.DWORD()
        get_security(str(path), fields, None, 0, ctypes.byref(size))
        if ctypes.get_last_error() != INSUFFICIENT_BUFFER:
            raise ctypes.WinError(ctypes.get_last_error())
        descriptor = ctypes.create_string_buffer(size.value)
        if not get_security(str(path), fields, descriptor, size, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        return descriptor

    descriptor = read_descriptor(source, OWNER | GROUP | DACL)
    temp_descriptor = read_descriptor(target, OWNER | GROUP)

    control = wintypes.WORD()
    revision = wintypes.DWORD()
    if not get_control(descriptor, ctypes.byref(control), ctypes.byref(revision)):
        raise ctypes.WinError(ctypes.get_last_error())
    inheritance = KEEP_DACL_PROTECTED if control.value & DACL_PROTECTED else KEEP_DACL_INHERITABLE
    fields = DACL | inheritance
    for flag, get_sid in ((OWNER, advapi.GetSecurityDescriptorOwner),
                          (GROUP, advapi.GetSecurityDescriptorGroup)):
        get_sid.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.BOOL),
        ]
        get_sid.restype = wintypes.BOOL
        source_sid = ctypes.c_void_p()
        target_sid = ctypes.c_void_p()
        defaulted = wintypes.BOOL()
        if not get_sid(descriptor, ctypes.byref(source_sid), ctypes.byref(defaulted)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not get_sid(temp_descriptor, ctypes.byref(target_sid), ctypes.byref(defaulted)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not equal_sid(source_sid, target_sid):
            fields |= flag
    if not set_security(str(target), fields, descriptor):
        raise ctypes.WinError(ctypes.get_last_error())
