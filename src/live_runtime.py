"""Build a private, version-pinned T3 server copy. Never modify T3's install."""
import hashlib
import json
from pathlib import Path
import shutil
import struct

MODULE = 'apps/server/dist/runtimeLayer-CG43C1Kr.mjs'
MODULE_SHA256 = '98eb8e44c8b7eb952ff0d38d0de3f1ad7dc9900851863958c79e85bde882b2fa'
NEEDLE = '\tconst ceiling = settingsService.managedPolicy?.limits?.maxRuntimeMode;\n\treturn {\n\t\timportRecentAgentThreads:'
HOOK = '''\tif (process.env.T3CODE_SYNC_LIVE_MODULE && process.env.T3CODE_SYNC_LIVE_CONFIG) {
        const extension = yield* tryPromise(() => import(process.env.T3CODE_SYNC_LIVE_MODULE));
        yield* extension.start({fx:{gen:gen$1,tryPromise,forkScoped,sleep,forever,catchCause,decodeUnknownSync,dateFromString:makeUnsafe$3},
            sql:yield* SqlClient,eventSink,threadCommands,runtimes,domainEvent:LiveDomainEventJson,
            configPath:process.env.T3CODE_SYNC_LIVE_CONFIG});
    }
'''


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_module(archive):
    with Path(archive).open('rb') as stream:
        _, size, _, length = struct.unpack('<4I', stream.read(16))
        if not 0 < length < 32 * 1024 * 1024 or size < length:
            raise ValueError('Unsupported T3 archive header.')
        header = json.loads(stream.read(length))
        entry = header
        for part in MODULE.split('/'):
            entry = entry['files'][part]
        stream.seek(8 + size + int(entry['offset']))
        raw = stream.read(entry['size'])
    if hashlib.sha256(raw).hexdigest() != MODULE_SHA256:
        raise ValueError('Live sync supports the verified Windows x64 T3 0.1.14 server only. Original T3 was left unchanged.')
    return header, entry, 8 + size, raw


def prepare(executable, destination):
    executable, destination = Path(executable).resolve(), Path(destination).resolve()
    original = executable.parent / 'resources/server.asar'
    if destination == original.parent or original.is_relative_to(destination):
        raise ValueError('The live server must have a separate destination.')
    header, entry, body_offset, raw = read_module(original)
    text = raw.decode('utf-8')
    if text.count(NEEDLE) != 1:
        raise ValueError('Unsupported T3 import service layout.')
    text = text.replace(NEEDLE, NEEDLE.replace('\treturn {\n', HOOK + '\treturn {\n', 1))
    text = text.replace('\n', '\nimport { Nl as LiveDomainEventJson } from "./model-DwEZ5ReU.mjs";\n', 1)
    changed = text.encode('utf-8')
    entry['offset'], entry['size'] = str(original.stat().st_size - body_offset), len(changed)
    block_size = entry.get('integrity', {}).get('blockSize', 4194304)
    entry['integrity'] = dict(algorithm='SHA256', hash=hashlib.sha256(changed).hexdigest(), blockSize=block_size,
        blocks=[hashlib.sha256(changed[i:i+block_size]).hexdigest() for i in range(0, len(changed), block_size)])
    data = json.dumps(header, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    payload = struct.pack('<I', len(data)) + data
    payload += b'\0' * (-len(payload) % 4)
    blob = struct.pack('<I', len(payload)) + payload
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / 'server.asar'
    temporary = target.with_suffix('.tmp')
    with original.open('rb') as source, temporary.open('wb') as out:
        out.write(struct.pack('<II', 4, len(blob)))
        out.write(blob)
        source.seek(body_offset)
        shutil.copyfileobj(source, out, 1024 * 1024)
        out.write(changed)
    unpacked = original.with_name('server.asar.unpacked')
    if unpacked.is_dir():
        shutil.copytree(unpacked, destination / 'server.asar.unpacked', dirs_exist_ok=True)
    temporary.replace(target)
    manifest = dict(t3Version='0.1.14', executable=str(executable), executableSha256=digest(executable),
                    sourceSha256=digest(original), serverSha256=digest(target))
    (destination / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


def validate(config):
    root = Path(config['live_runtime_dir'])
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    if (str(Path(config['t3_exe']).resolve()) != manifest['executable'] or
            digest(config['t3_exe']) != manifest['executableSha256'] or
            digest(root / 'server.asar') != manifest['serverSha256']):
        raise ValueError('T3 or its live server changed. Reinstall a compatible live-sync release; no server was started.')
    return root / 'server.asar/apps/server/dist/bin.mjs'
