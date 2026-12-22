"""Follow bake.pid until that Windows process exits. Only write progress.html."""
from datetime import datetime
import gzip
from html import escape
import json
from pathlib import Path
import re

RESULTS = Path(__file__).resolve().parents[2] / 'test-results'
WORK = RESULTS / 'atlas-campus12'
AUX = RESULTS / 'campus-aux12'
REFERENCE = 9_496_000_000
INTERVAL = 15
PAGE = re.compile(rb'^([\d.]+)s Page (\d+) (\d+) (\d+) points (\d+) WebP bytes')
READY = re.compile(rb'^([\d.]+)s Atlas ready:')


def load(path):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):
        return {}


def tail(path):
    try:
        with path.open('rb') as f:
            f.seek(max(0, path.stat().st_size - 4096))
            return f.read().decode('utf-8', errors='replace').strip().splitlines()
    except OSError:
        return []


def clock(stamp):
    return datetime.fromtimestamp(stamp).strftime('%m-%d %H:%M:%S') if stamp else '等待记录'


def duration(seconds):
    minutes = max(1, round(seconds / 60))
    h, m = divmod(minutes, 60)
    return f'{h} 小时 {m:02d} 分' if h else f'{m} 分钟'


class Pages:
    """Only consume complete new log lines, including pages in an open mesh."""
    def __init__(self):
        self.pos = self.points = self.count = self.size = 0
        self.ready = self.seconds = self.updated = self.resumed = 0
        self.latest = ''

    def read(self):
        with (WORK / 'bake.log').open('rb') as f:
            if f.seek(0, 2) < self.pos:
                self.__init__()
            f.seek(self.pos)
            for line in f:
                if not line.endswith(b'\n'):
                    break
                self.pos += len(line)
                if m := PAGE.match(line):
                    self.seconds = float(m[1])
                    self.points += int(m[4])
                    self.size += int(m[5])
                    self.count += 1
                    self.latest = f'{int(m[2])} / {int(m[3])}'
                elif m := READY.match(line):
                    # A resumed bake appends to this log with a new clock.
                    self.ready = self.seconds = float(m[1])
                    self.resumed = self.points
        self.updated = (WORK / 'bake.log').stat().st_mtime


def auxiliary():
    path = AUX / 'bake.log'
    if not path.is_file():
        return ''
    stages = {'receivers':'台阶与座椅', 'gi':'环境间接光', 'ground':'地面光照', 'wall':'建筑立面'}
    done = [label for key, label in stages.items() if (AUX / (key + '.done')).exists()]
    lines = tail(path)
    error = tail(AUX / 'bake.err')
    status = '正在准备场景'
    if (AUX / 'verified.json').is_file():
        status = '已完成校验'
    elif any('Traceback' in s for s in error):
        status = '发生错误　' + escape(error[-1][:200])
    elif len(done) == len(stages):
        # Each 5 cm band has eight columns for each of the three skies.
        root = AUX / 'ground-5'
        packets = [{p.name for p in (root / key).glob('*.rgba')} for key in ('sun','gold','night')]
        common = set.intersection(*packets)
        n = sum(all(f'{i}-{j}.rgba' in common for i in range(8)) for j in range(32))
        status = f'精细地面已完成 {n} / 32 条带' if n < 32 else '正在打包精细地面'
    elif lines:
        for s in lines:
            if m := re.search(r' Tracing (\w+)', s):
                status = '正在烘焙' + stages.get(m[1], '辅助光照')
            if m := re.search(r' (tracing|ground|facade) (\d+) / (\d+)',s):
                label = {'tracing':'环境间接光','ground':'地面光照','facade':'建筑立面'}[m[1]]
                status = f'{label}　{m[2]} / {m[3]}'
    note = '、'.join(done) or '暂无已完成的图层'
    return (f'<aside><div class="row"><b>辅助烘焙</b><span>{status}</span></div>'
            f'<p>已校验 {len(done)} / 4 层　·　{note}</p>'
            f'<small>辅助任务更新于 {clock(path.stat().st_mtime)}</small></aside>')


def report(log, pid, code):
    job = load(WORK / 'snapshot/job.json')
    progress = load(WORK / 'progress.json')
    total, done, empty = (progress.get(k, 0) for k in ('total', 'done', 'empty'))
    errors = progress.get('errors', [])
    processed = done + empty
    complete = bool(total and processed == total and not errors)
    running = code is None
    stderr = tail(WORK / 'bake.err')
    counts = [m.groups() for s in stderr if (m := re.match(r'Verified (\d+)/(\d+) receivers', s))]
    index = WORK / 'bundled/v2/index.bin'
    finished = complete and code == 0 and index.exists() and (WORK / 'bundled/BonesLight.bin').exists()
    warning = ''
    if finished:
        status = '本地打包完成'
    elif not running:
        status = '进程已结束'
        warning = f'退出码 {code}，未确认完整打包。' + ' '.join(stderr[-2:])
    elif (WORK / 'STOP').exists():
        status = '正在停止'
    elif complete:
        status = '正在打包校验'
    else:
        status = '正在烘焙' if log.count else '正在准备场景'
    if errors:
        warning += f' {len(errors)} 项错误，最近一次为 {errors[-1]}'
    elif running and any('Traceback' in line for line in stderr):
        warning += ' '.join(stderr[-2:])
    stage = '等待所有网格完成'
    if counts:
        stage = f'已校验 {counts[-1][0]} / {counts[-1][1]} 个有效网格'
    if finished:
        rows = json.loads(gzip.decompress(index.read_bytes()))['meshes']
        stage = f'已校验 {len(rows):,} 个网格，共 {sum(len(r[4][0]) for r in rows):,} 个 WebP 包'
    elapsed = log.seconds - log.ready
    rate = (log.points - log.resumed) / elapsed if elapsed > 0 else 0
    eta = '正在估算'
    if complete:
        eta = '已完成'
    elif not running:
        eta = '已停止'
    elif log.points >= REFERENCE:
        eta = '已达参考点数'
    elif rate and elapsed >= 15:
        eta = '约 ' + duration((REFERENCE - log.points) / rate)
    stamp = max(progress.get('time', 0), log.updated)
    if complete and stderr:
        stamp = max(stamp, (WORK / 'bake.err').stat().st_mtime)
    refresh = f'<meta http-equiv="refresh" content="{INTERVAL}">' if running else ''
    note = f'每 {INTERVAL} 秒自动刷新' if running else '监控已随进程结束'
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">{refresh}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{status} · UBC 全校光照</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#0d1e26;color:#eef5f3;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}}
main{{max-width:910px;margin:auto;padding:clamp(20px,5vw,54px) 22px}}
header,footer,.row{{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}}
header{{border-bottom:1px solid #334952;padding-bottom:18px;font-size:13px;letter-spacing:.1em}}
header b,strong{{color:#a3e6c7}}h1{{margin:26px 0 2px;font-size:clamp(25px,4vw,36px);font-weight:580}}
p,footer,small{{color:#acc2c9}}p{{margin:.2em 0}}section,aside{{margin:22px 0;padding:24px;background:#162d36;border-radius:13px}}
strong{{display:block;font-size:clamp(28px,5vw,47px);line-height:1.5;margin-bottom:5px}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:13px;margin:12px 0}}
.grid b{{font-size:clamp(19px,3vw,25px);font-weight:550;display:block}}
progress{{display:block;appearance:none;border:none;width:100%;height:8px;overflow:hidden;border-radius:4px;margin:14px 0;background:#2d4a56;color:#a3e6c7}}
progress::-webkit-progress-bar{{background:#2d4a56}}progress::-webkit-progress-value{{background:#a3e6c7}}progress::-moz-progress-bar{{background:#a3e6c7}}
small,footer{{font-size:13px}}.warn{{background:#472c27;color:#ffd2b0}}aside{{overflow-wrap:anywhere}}
footer{{padding-top:14px;border-top:1px solid #334952}}@media(max-width:580px){{section,aside{{padding:17px}}.grid{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body><main>
<header><span>UBC　/　VANCOUVER</span><b>{status}</b></header>
<h1>全校光照烘焙</h1><p>白天、日落、夜间　·　每像素 {job.get('step', .05)*100:g} 厘米　·　每点 {job.get('samples', 12)} 条光线　·　最多 {job.get('bounces', 4)} 次反弹</p>
{f'<aside class="warn">{escape(warning[:700])}</aside>' if warning else ''}
<section><span>烘焙剩余时间估算</span><strong>{eta}</strong>
<div class="grid"><div><small>累计采样点</small><b>{log.points:,}</b></div>
<div><small>平均每秒采样点</small><b>{rate:,.0f}</b></div><div><small>本轮已写光照页</small><b>{log.count:,}</b></div></div>
<p>按本轮已记录的采样点速度和上轮约 94.96 亿个采样点推算。场景复杂度会影响速度，早期估算波动较大。打包和校验另计。</p></section>
<section><div class="row"><b>网格任务</b><span>已处理 {processed:,} / {total:,}</span></div>
<progress aria-label="已处理网格数" max="{total or 1}" value="{processed}"></progress>
<div class="grid"><div><small>完成有效网格包</small><b>{done:,}</b></div>
<div><small>跳过空网格</small><b>{empty:,}</b></div><div><small>错误</small><b>{len(errors):,}</b></div></div>
<p>网格大小不同，任务占比不能直接换算为工时。</p>
<p>最后写入的网格与页号　{log.latest or '—'}　·　累计 WebP 数据 {log.size / 1048576:,.1f} MiB</p>
<p>1 MiB 分包　·　{stage}</p></section>
{auxiliary()}
<footer><span>最近更新　{clock(stamp)}（本机时间）</span><span>进程 {pid}　·　{note}</span></footer>
</main></body></html>"""


def monitor():
    # Holding the wrapper's process handle covers tracing and staging, and
    # cannot accidentally follow a different process assigned the same PID.
    import ctypes as c
    from ctypes import wintypes as w
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    kernel.OpenProcess.restype = w.HANDLE
    kernel.WaitForSingleObject.argtypes = (w.HANDLE, w.DWORD)
    kernel.WaitForSingleObject.restype = w.DWORD
    kernel.GetExitCodeProcess.argtypes = (w.HANDLE, c.POINTER(w.DWORD))
    kernel.CloseHandle.argtypes = (w.HANDLE,)
    pid = int((WORK / 'bake.pid').read_text(encoding='utf-8-sig'))
    handle = kernel.OpenProcess(0x100000 | 0x1000, False, pid)
    if not handle:
        raise c.WinError(c.get_last_error())
    log = Pages()
    try:
        delay = 0
        while True:
            result = kernel.WaitForSingleObject(handle, delay)
            if result not in (0, 258):
                raise c.WinError(c.get_last_error())
            code = w.DWORD()
            if not result and not kernel.GetExitCodeProcess(handle, c.byref(code)):
                raise c.WinError(c.get_last_error())
            try:
                log.read()
                page = report(log, pid, None if result else code.value)
                (WORK / 'progress.html').write_text(page, encoding='utf-8')
            except OSError:
                if not result:
                    raise
            if not result:
                return
            delay = INTERVAL * 1000
    finally:
        kernel.CloseHandle(handle)


if __name__ == '__main__':
    monitor()
