"""macOS process guard. Inspect processes/files; never terminate an application."""
import ctypes
import errno
import json
import os
from pathlib import Path
import subprocess


def command(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=20)


def process_path(pid):
    library = ctypes.CDLL('/usr/lib/libproc.dylib', use_errno=True)
    library.proc_pidpath.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    library.proc_pidpath.restype = ctypes.c_int
    buffer = ctypes.create_string_buffer(4096)
    if not library.proc_pidpath(pid, buffer, len(buffer)):
        error = ctypes.get_errno()
        if error in (errno.ESRCH, errno.ENOENT):
            return None
        raise OSError(error, 'Cannot inspect process executable')
    return Path(os.fsdecode(buffer.value)).resolve()


def app_bundle(exe):
    return next((p for p in exe.parents if p.suffix == '.app'), None)


def running(home, exe, error_type):
    try:
        runtime = home / 'userdata/server-runtime.json'
        runtime_pid = None
        if runtime.exists():
            runtime_pid = json.loads(runtime.read_text(encoding='utf-8'))['pid']
            if type(runtime_pid) is not int or runtime_pid <= 0:
                raise ValueError('Invalid server pid')
        inventory = command(['/bin/ps', '-axww', '-o', 'pid=,ppid=,uid=,stat='])
        if inventory.returncode or inventory.stderr.strip():
            raise OSError('Process inventory unavailable')
        processes = {}
        for line in inventory.stdout.splitlines():
            pid, parent, uid, state = line.split()
            processes[int(pid)] = (int(parent), int(uid), state)
        if os.getpid() not in processes:
            raise OSError('Process inventory incomplete')
        target = exe.resolve()
        bundle = app_bundle(target)
        database = (home / 'userdata/statev2.sqlite').resolve()
        worker_args = str(Path(__file__).with_name('writer.cjs')) + ' ' + str(database)
        workers = {os.getpid()}
        for pid, (parent, uid, state) in processes.items():
            if pid == os.getpid() or state.startswith('Z'):
                continue
            if uid != os.getuid():
                if pid == runtime_pid:
                    raise OSError('Recorded server belongs to another user')
                continue
            path = process_path(pid)
            if path is None:
                continue
            if path == target or (bundle is not None and bundle in path.parents):
                return True
            if path.name.lower() in ('t3', 't3code', 't3-code', 't3 code', 't3 code (beta)'):
                return True
            generic = path.name.lower() in ('node', 'bun', 'electron')
            if generic:
                args = command(['/bin/ps', '-ww', '-p', str(pid), '-o', 'args='])
                if args.returncode:
                    # Process may have exited. A live, unreadable PID is unsafe.
                    if process_path(pid) is not None:
                        raise OSError('Cannot inspect runtime arguments')
                    continue
                text = args.stdout.strip()
                if parent == os.getpid() and text.endswith(' ' + worker_args):
                    workers.add(pid)
                    continue
                if 'server.asar/' in text and 't3' in text.lower():
                    return True
                if pid == runtime_pid:
                    raise OSError('Recorded server PID has an ambiguous runtime')
        # Handles also catch standalone/background servers and renamed wrappers.
        files = [str(p) for p in (database, Path(str(database) + '-wal'), Path(str(database) + '-shm')) if p.exists()]
        if files:
            handles = command(['/usr/sbin/lsof', '-nP', '-a', '-u', str(os.getuid()), '-Fp', '--'] + files)
            if handles.returncode not in (0, 1) or handles.stderr.strip():
                raise OSError('Open database handles cannot be inspected: ' + handles.stderr.strip())
            holders = set()
            for line in handles.stdout.splitlines():
                # Apple's older lsof includes descriptor records even with -Fp.
                if line.startswith('f') and holders:
                    continue
                if not line.startswith('p') or not line[1:].isdigit():
                    raise ValueError('Invalid open-file inventory')
                holders.add(int(line[1:]))
            if handles.returncode == 1 and holders:
                raise OSError('Incomplete open-file inventory')
            if holders - workers:
                return True
        return False
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        raise error_type('Cannot inspect macOS T3 processes; refusing to write: ' + str(exc)) from exc
