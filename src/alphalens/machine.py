"""How much memory the laptop has left."""
import ctypes
import time


def memory():
    """GB of free RAM, and GB Windows can still hand out to programs."""
    class Status(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in
                    ("ram", "ram_free", "commit", "commit_free", "virtual", "virtual_free", "extended")]
    m = Status()
    m.size = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ram_free / 2**30, m.commit_free / 2**30


def enough(give_back=lambda: None, room=4.0, tries=16) -> bool:
    """Waits up to four minutes for `room` GB to be free in both counts."""
    for _ in range(tries):
        give_back()
        if min(memory()) >= room:
            return True
        time.sleep(15)
    return False
