#!/usr/bin/env python3
"""방송 클립에서 짤을 영상(mp4)+움짤(gif) 한 쌍으로 만든다. 표준 라이브러리만 쓴다.

  jjal.py check                                   도구 확인
  jjal.py search "검색어" ["검색어2" ...]         유튜브 후보 (공식 채널 먼저)
  jjal.py subs <주소> [<주소> ...] -w 낱말 [...]  자막에서 대사와 시각 찾기 (-w 없으면 전체)
  jjal.py get <주소> <시작> <끝>                  그 구간만 임시 폴더로 (720p, 소리 포함)
  jjal.py sheet <파일> [--start 0] [--dur 10] [--step 0.5]   캡처 시트
  jjal.py scenes <파일> [--start 0] [--dur 10]    장면이 바뀌는 시각
  jjal.py make <파일> <시작> <길이>               한 쌍 만들고 검수 시트까지 (임시 폴더)
  jjal.py save <make가 알려 준 이름> <분류> <대사> --out <저장 폴더>   번호를 매겨 저장
시각은 모두 초. get 이후로는 받은 파일 안에서의 시각이다.
"""
import argparse, json, re, shutil, subprocess, sys, tempfile, unicodedata, uuid
from pathlib import Path

for s in (sys.stdout, sys.stderr):
    s.reconfigure(encoding="utf-8", errors="replace")
TMP = Path(tempfile.gettempdir()) / "jjal"
LIMIT = 10_000_000
OFFICIAL = ("MBC", "KBS", "SBS", "JTBC", "tvN", "EBS", "ENA", "엠뚜루마뚜루", "엠빅", "픽잇", "TV-People",
            "원더독스 라커룸", "스브스", "채널십오야", "채널A", "MBN", "TV조선", "TVCHOSUN", "티빙", "TVING", "Mnet")
INSTALL = """설치 방법
  맥:     brew install yt-dlp ffmpeg
  윈도우: winget install yt-dlp.yt-dlp Gyan.FFmpeg   (설치 뒤 창을 새로 연다)
  리눅스: sudo apt install ffmpeg && pipx install yt-dlp"""


def run(cmd, ok_fail=False, timeout=600):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", stdin=subprocess.DEVNULL, timeout=timeout)
    if r.returncode and not ok_fail:
        if "403" in r.stderr:
            sys.exit("유튜브 403: 이 영상은 받지 못했습니다. 우회하지 말고 같은 장면이 있는 다른 공식 클립을 찾으세요.")
        sys.exit(f"실패: {Path(cmd[0]).name}\n{r.stderr[-600:]}")
    return r


def ytdlp(*a, **k):
    return run(["yt-dlp", "--encoding", "utf-8", "--no-playlist", *a], **k)


def ffmpeg(*a, **k):
    return run(["ffmpeg", "-v", "error", "-nostdin", "-y", *a], **k)


def probe(f):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height",
             "-of", "json", f])
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    return float(d["format"]["duration"]), v, a


def volume(f, start=None, dur=None):
    """(평균 dB, 최대 dB)"""
    pre = [] if start is None else ["-ss", max(0, start), "-t", dur]
    e = run(["ffmpeg", "-nostdin", *pre, "-i", f, "-vn", "-af", "volumedetect", "-f", "null", "-"]).stderr
    g = lambda k: float(m[1]) if (m := re.search(k + r"_volume: (-?[\d.]+) dB", e)) else -99.0
    return g("mean"), g("max")


def url(v):
    return v if v.startswith("http") else f"https://www.youtube.com/watch?v={v}"


def check(_):
    missing = [t for t in ("yt-dlp", "ffmpeg", "ffprobe") if not shutil.which(t)]
    print(f"Python {sys.version.split()[0]} · 임시 폴더 {TMP}")
    if missing:
        sys.exit(f"없는 도구: {', '.join(missing)}\n{INSTALL}")
    print("yt-dlp, ffmpeg, ffprobe 모두 있음")


def search(a):
    seen = {}
    for q in a.query:
        for l in ytdlp("--flat-playlist", "-j", f"ytsearch15:{q}", ok_fail=True).stdout.splitlines():
            if l.startswith("{"):
                v = json.loads(l)
                seen.setdefault(v["id"], v)
    if not seen:
        sys.exit("검색 결과가 없습니다")
    off = lambda v: any(o.lower() in (v.get("channel") or "").lower() for o in OFFICIAL)
    for v in sorted(seen.values(), key=lambda v: (not off(v), -(v.get("view_count") or 0))):
        print(f"{'공식?' if off(v) else '  -  '} {url(v['id'])} {int(v.get('duration') or 0):5d}초 "
              f"{v.get('view_count') or 0:>10,}회 [{v.get('channel')}] {v.get('title')}")
    print("'공식?'은 채널 이름만 보고 붙인 표시입니다. 사칭 채널이 아닌지 확인하세요.")


def norm(s):
    return re.sub(r"[\s.,!?~…\"']", "", unicodedata.normalize("NFC", s))


def subs(a):
    d = TMP / "subs"
    d.mkdir(parents=True, exist_ok=True)
    for u in a.urls:
        vid = re.search(r"(?:v=|youtu\.be/|shorts/|^)([\w-]{11})(?![\w-])", u)
        if not vid:
            sys.exit(f"주소를 읽지 못했습니다: {u}")
        f = d / f"{vid[1]}.ko.json3"
        if not f.exists():
            ytdlp("--skip-download", "--write-auto-subs", "--sub-langs", "ko", "--sub-format", "json3",
                  "-o", d / "%(id)s", url(vid[1]), ok_fail=True)
        print(f"## {url(vid[1])}")
        if not f.exists():
            print("  자막 없음 → 구간을 받아 2초 간격 시트로 눈으로 찾으세요")
            continue
        rows = []
        for e in json.loads(f.read_text(encoding="utf-8"))["events"]:
            t = "".join(s.get("utf8", "") for s in e.get("segs", [])).strip()
            if t:
                rows.append((e["tStartMs"] / 1000, t))
        hit = 0
        for i, (s, t) in enumerate(rows):
            nxt = rows[i + 1][1] if i + 1 < len(rows) else ""
            # 두 줄에 걸친 대사도 잡는다. 다음 줄에만 있는 말은 다음 차례에 나온다
            if not a.words or any(norm(w) in norm(t) or (norm(w) in norm(t + nxt) and norm(w) not in norm(nxt))
                                  for w in a.words):
                hit += 1
                ctx = t if not a.words else " / ".join(x[1] for x in rows[max(0, i - 1):i + 3])
                print(f"  {s:7.1f}  {ctx}")
        if not hit:
            print("  없음 (자동 자막은 오타가 많으니 비슷한 표기나 짧은 낱말로 다시)")


def get(a):
    if not 0 < a.end - a.start <= 300:
        sys.exit("구간은 300초까지")
    TMP.mkdir(parents=True, exist_ok=True)
    out = TMP / f"raw_{uuid.uuid4().hex[:6]}.mp4"
    ytdlp("-f", "bv*[height<=720]+ba/b[height<=720]", "--merge-output-format", "mp4",
          "--download-sections", f"*{a.start}-{a.end}", "--force-keyframes-at-cuts", "-o", out, url(a.url))
    dur, v, au = probe(out)
    if not au:
        sys.exit("소리가 없는 파일입니다. 다른 클립을 찾으세요.")
    print(f"{out}\n{v['width']}x{v['height']} · {dur:.1f}초 · 소리 {au['codec_name']}\n파일의 0초 = 원본 {a.start}초")


def sheet(a):
    total, *_ = probe(a.file)
    dur = min(a.dur, total - a.start)
    if dur <= 0:
        sys.exit(f"영상 길이({total:.1f}초)를 넘는 시작 시각입니다")
    cols, n = 5, max(1, int(dur / a.step + 1e-6))
    if n > 60:
        sys.exit(f"{n}장은 너무 많습니다. --step을 늘리거나 --dur을 나누세요(60장까지).")
    rows = -(-n // cols)
    out = TMP / f"sheet_{uuid.uuid4().hex[:6]}.jpg"
    TMP.mkdir(parents=True, exist_ok=True)
    # round=up·start_time=0 이라야 칸마다 시작+순번×간격의 화면이 나온다
    ffmpeg("-ss", a.start, "-t", dur, "-i", a.file, "-an", "-vf",
           f"fps=1/{a.step}:start_time=0:round=up,scale=384:-2,tile={cols}x{rows}:padding=4", "-frames:v", 1, "-q:v", 3, out)
    print(out)
    for r in range(rows):
        print(f"  {r + 1}줄: " + "  ".join(f"{a.start + i * a.step:.2f}" for i in range(r * cols, min(n, (r + 1) * cols))))


def cuts(f, start, dur):
    e = run(["ffmpeg", "-nostdin", "-ss", start, "-t", dur, "-i", f, "-an", "-vf",
             "select='gt(scene,0.25)',showinfo", "-f", "null", "-"]).stderr
    return [start + float(x) for x in re.findall(r"pts_time:([\d.]+)", e)]


def scenes(a):
    c = cuts(a.file, a.start, a.dur)
    print("장면 전환: " + (" ".join(f"{x:.2f}" for x in c) or "없음"))


def frames(f, out):
    """첫 프레임과 마지막 프레임을 포함한 6장"""
    r = run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_frames", "-show_entries",
             "stream=nb_read_frames", "-of", "csv=p=0", f])
    n = int(re.search(r"\d+", r.stdout)[0])
    pick = sorted({round(i * (n - 1) / 5) for i in range(6)})
    ffmpeg("-i", f, "-an", "-vf", "select='" + "+".join(f"eq(n,{p})" for p in pick) +
           f"',scale=384:-2,tile={len(pick)}x1:padding=4", "-frames:v", 1, out)


def make(a):
    if not 0.5 <= a.dur <= 15:
        sys.exit("길이는 0.5~15초")
    total, _, au = probe(a.file)
    if a.start < 0 or a.start + a.dur > total + 0.05:
        sys.exit(f"구간이 영상 길이({total:.1f}초)를 벗어납니다")
    if not au:
        sys.exit("원본에 소리가 없습니다")
    key = "draft_" + uuid.uuid4().hex[:6]
    mp4, gif = TMP / f"{key}.mp4", TMP / f"{key}.gif"
    # -ss와 -t는 꼭 -i 앞에. 뒤에 두면 palettegen이 영상 끝까지 읽는다
    src = ("-ss", a.start, "-t", a.dur, "-i", a.file)
    ffmpeg(*src, "-vf", "scale=-2:720", "-c:v", "libx264", "-crf", 20, "-preset", "fast", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", mp4)
    for w, fps in ((540, 15), (540, 12), (480, 12), (420, 10), (360, 10), (300, 8)):
        ffmpeg(*src, "-an", "-vf", f"fps={fps},scale={w}:-2:flags=lanczos,split[a][b];"
               "[a]palettegen=max_colors=200:stats_mode=diff[p];"
               "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", 0, gif)
        if gif.stat().st_size <= LIMIT:
            break
    else:
        sys.exit("가장 작게 줄여도 10MB가 넘습니다. 길이를 줄이세요.")

    bad = []
    d1, v1, a1 = probe(mp4)
    d2, *_ = probe(gif)
    mean, peak = volume(mp4) if a1 else (-99, -99)
    if v1["codec_name"] != "h264" or v1["height"] != 720 or not a1 or a1["codec_name"] != "aac":
        bad.append("mp4 형식이 H.264+AAC 720p가 아님")
    if peak < -50:
        bad.append("소리가 없거나 거의 무음")
    if abs(d1 - d2) > 0.2:
        bad.append(f"두 파일 길이가 다름({d1:.2f} / {d2:.2f}초)")
    print(f"이름: {key}\n영상 {d1:.2f}초 {v1['width']}x{v1['height']} {mp4.stat().st_size / 1e6:.1f}MB · "
          f"소리 평균 {mean:.0f}dB 최대 {peak:.0f}dB\n움짤 {d2:.2f}초 {w}px {fps}fps {gif.stat().st_size / 1e6:.1f}MB")
    c = cuts(a.file, a.start, a.dur)
    if c:
        print("안에 장면 전환 있음: " + " ".join(f"{x:.2f}" for x in c) + " (다른 컷이 섞였는지 확인)")
    for name, s in (("시작", 0), ("끝", d1 - 0.2)):
        if volume(mp4, s, 0.2)[0] > mean - 6:
            print(f"참고: {name} 0.2초에 소리가 큼. 말이 끊기지 않았는지 자막 시각과 맞춰 보기(응원 소리일 수도 있음)")
    for f in (mp4, gif):
        o = TMP / f"{key}_{f.suffix[1:]}_check.png"
        frames(f, o)
        print(f"검수 시트: {o}")
    if bad:
        sys.exit("❌ " + " · ".join(bad))
    print("기계 검사 통과. 시트를 눈으로 본 뒤 save")


def save(a):
    out = Path(a.out).expanduser()
    if not out.is_dir():
        sys.exit(f"저장 폴더가 없습니다: {out}")
    src = [TMP / f"{a.key}.{x}" for x in ("mp4", "gif")]
    if not all(f.exists() for f in src):
        sys.exit("make로 만든 파일을 찾지 못했습니다")
    clean = lambda s: re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", unicodedata.normalize("NFC", s)).strip(" .")
    nums = [int(m[1]) for f in out.iterdir() if (m := re.match(r"(\d+)_", f.name))]
    stem = f"{max(nums, default=0) + 1:02d}_{clean(a.tag).replace('_', ' ')}_{clean(a.line)}"
    for f in src:
        dst = out / (stem + f.suffix)
        with open(dst, "xb") as w, open(f, "rb") as r:  # x: 이미 있으면 덮어쓰지 않고 멈춘다
            shutil.copyfileobj(r, w)
        print(f"{dst} ({dst.stat().st_size / 1e6:.1f}MB)")


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sp = p.add_subparsers(required=True)
def cmd(f, *args, **opts):
    x = sp.add_parser(f.__name__)
    for n, k in args:
        x.add_argument(n, **k)
    for n, k in opts.items():
        x.add_argument("--" + n, **k)
    x.set_defaults(f=f)
    return x
F, S = {"type": float}, {}
cmd(check)
cmd(search, ("query", {"nargs": "+"}))
cmd(subs, ("urls", {"nargs": "+"})).add_argument("-w", dest="words", nargs="+")
cmd(get, ("url", S), ("start", F), ("end", F))
cmd(sheet, ("file", S), start={"type": float, "default": 0}, dur={"type": float, "default": 10}, step={"type": float, "default": 0.5})
cmd(scenes, ("file", S), start={"type": float, "default": 0}, dur={"type": float, "default": 10})
cmd(make, ("file", S), ("start", F), ("dur", F))
cmd(save, ("key", S), ("tag", S), ("line", S), out={"required": True})
if __name__ == "__main__":
    a = p.parse_args()
    a.f(a)
