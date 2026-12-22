"""Worker limits for independent MapInfo 15 layouts, with ordered downstream delivery."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from contextlib import ExitStack
from itertools import groupby
from threading import Lock
import os

from . import pens


def recommended(ram_gib=None):
    if ram_gib is None:
        if os.name != "nt":
            return 1
        import ctypes
        kib = ctypes.c_ulonglong()
        try:
            if not ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kib)):
                return 1
        except (AttributeError, OSError):
            return 1
        ram_gib = kib.value / 1024**2
    return 4 if ram_gib >= 64 else 2 if ram_gib >= 32 else 1


class ProfileGroup(ExitStack):
    """One profile lock per batch of consecutive layouts with the same PEN.

    Acquire lazily: an all-cache hit needs neither a profile switch nor MapInfo.
    Restore only after every worker has released its private COM object.
    """
    def __init__(self, expected):
        super().__init__()
        self.expected = expected
        self.guard = Lock()
        self.active = None

    def ensure(self, work, choice, digest):
        if digest != self.expected:
            raise ValueError("Нельзя смешивать разные PEN в параллельной группе")
        with self.guard:
            if self.active is None:
                self.active = self.enter_context(pens.session(work, choice, digest))
            if pens.digest(self.active) != digest:
                raise ValueError("PEN изменился во время параллельного экспорта")


def acquire(job, work):
    """Bound live full-sized rasters and stop scheduling as soon as a worker fails."""
    limit = job.data["processes"]
    def style(item):
        return job.styles[item[1].source.parent]["sha256"]
    for digest, items in groupby(enumerate(job.sheets), key=style):
        with ProfileGroup(digest) as group:
            job.profile_group = group
            if limit == 1:
                for idx,s in items:
                    job.check()
                    yield idx,s,job.export(s,work)
                continue
            pending = {}
            with ThreadPoolExecutor(max_workers=limit, thread_name_prefix="MapInfo") as pool:
                try:
                    def submit():
                        job.check()
                        item = next(items, None)
                        if item is not None:
                            pending[pool.submit(job.export,item[1],work)] = item
                    for _ in range(limit):
                        submit()
                    while pending:
                        job.check()
                        ready,_ = wait(pending, timeout=.25, return_when=FIRST_COMPLETED)
                        for task in ready:
                            if task.exception() is not None:
                                task.result()
                        while ready:
                            task = ready.pop()
                            idx,s = pending.pop(task)
                            yield idx,s,task.result()
                            del task
                            submit()
                except BaseException:
                    job.abort.set()
                    for future in pending:
                        future.cancel()
                    raise
