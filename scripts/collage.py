"""Pack local images onto a custom-aspect sheet. Python 3.10+, Pillow 11+."""
import argparse
import json
from fractions import Fraction
import math
import re
import sys
from itertools import accumulate
from pathlib import Path
from typing import NamedTuple

from PIL import ImageChops, ImageStat, Image, ImageFilter, ImageOps

W, H = 2560, 1440
TARGET = W / H
FORMATS = ".jpg .jpeg .jfif .jpe .png .apng .webp .tif .tiff .bmp .gif .avif .heic .heif .ico .jp2".split()
BG = (24, 26, 30)


class Tile(NamedTuple):
    # Aspect at zero crop, sum of squared area shares, smallest area share, structure.
    ratio: float
    squares: float
    smallest: float
    tree: object


def join(a, b, across):
    r, s = a.ratio, b.ratio
    p = (r if across else s) / (r + s)
    q = 1 - p
    return Tile(r+s if across else r*s/(r+s),
                a.squares*p*p + b.squares*q*q,
                min(a.smallest*p, b.smallest*q), (across, p, a.tree, b.tree))


def imbalance(t, n):
    return n*t.squares - 1 + 1.7 * max(0, .53 - n*t.smallest)**2


def score(t, n):
    # Scaling an ideal tiling to the target changes every aspect by the same factor.
    loss = abs(math.log(t.ratio/TARGET))
    return loss + .39*imbalance(t, n)


def mosaic(order, ratios):
    """Keep a beam of balanced slicing trees per interval, diverse in aspect."""
    n = len(order)
    cache = {(i, i+1): [Tile(ratios[j], 1, 1, j)] for i, j in enumerate(order)}
    for size in range(2, n+1):
        for lo in range(n-size+1):
            hi = lo + size
            best = {}
            for mid in sorted(range(lo+1, hi), key=lambda k: abs(2*k-lo-hi)):
                for a in cache[lo, mid]:
                    for b in cache[mid, hi]:
                        for across in (True, False):
                            t = join(a, b, across)
                            key = round(35*math.log(t.ratio))
                            cost = imbalance(t, size)
                            if key not in best or cost < best[key][0]:
                                best[key] = (cost, t)
            if size == n:
                return min((t for _, t in best.values()), key=lambda t: score(t, n))
            def rank(pair):
                cost, t = pair
                return cost + .13 * abs(math.log(t.ratio / TARGET))
            cache[lo, hi] = [t for _, t in sorted(best.values(), key=rank)[:14]]
    return cache[0, 1][0]


def flatten(node, x, y, w, h):
    if isinstance(node, int):
        yield node, x, y, w, h
        return
    across, p, left, right = node
    if across:
        u = round(w*p)
        yield from flatten(left, x, y, u, h)
        yield from flatten(right, x+u, y, w-u, h)
    else:
        v = round(h*p)
        yield from flatten(left, x, y, w, v)
        yield from flatten(right, x, y+v, w, h-v)


def edges(weights, extent):
    total = sum(weights)
    if len(weights) > extent:
        raise ValueError("Too many cells for this axis")
    last = 0
    for i, amount in enumerate(accumulate(weights)):
        end = min(extent-len(weights)+i+1, max(last+1, round(extent*amount/total)))
        yield last, end-last
        last = end


def strips(order, ratios, columns, count, weighted):
    """Pack justified rows or columns in linear time, with integer boundaries."""
    width, height = (H, W) if columns else (W, H)
    values = [1/ratios[i] if columns else ratios[i] for i in order]
    n = len(values)
    total = sum(values)
    groups = []
    start = 0
    consumed = 0
    for k in range(1, count+1):
        end = start + 1
        limit = min(start+width, n-count+k)
        if weighted:
            goal = total*k/count
            consumed += values[start]
            while end < limit and consumed + .5*values[end] < goal:
                consumed += values[end]
                end += 1
            while end < n-(count-k)*width:
                consumed += values[end]
                end += 1
        else:
            end = round(n*k/count)
        groups.append((start, end))
        start = end
    heights = [1/sum(values[i:j]) for i, j in groups]
    for (i, j), (y, h) in zip(groups, edges(heights, height)):
        for idx, (x, w) in zip(order[i:j], edges(values[i:j], width)):
            yield (idx, y, x, h, w) if columns else (idx, x, y, w, h)


def quality(boxes, ratios):
    n = len(ratios)
    if len(boxes) != n or any(min(b[3:]) < 1 for b in boxes):
        return math.inf
    err = [abs(math.log((w/h)/ratios[i])) for i,x,y,w,h in boxes]
    area = [w*h*n/(W*H) for i,x,y,w,h in boxes]
    var = sum((a-1)**2 for a in area)/n
    return .8*sum(err)/n + .2*max(err) + .39*var + .7*max(0,.53-min(area))**2


def layout(ratios, ordered=False):
    n = len(ratios)
    if not 1 <= n <= W*H:
        raise ValueError(f"Need 1 to {W*H} inputs for at least one pixel per image")
    original = list(range(n))
    orders = [original]
    if not ordered and n > 2 and max(ratios)/min(ratios) > 1.03:
        by_size = sorted(original, key=ratios.__getitem__)
        zigzag = [by_size[i//2 if i%2 == 0 else -1-i//2] for i in original]
        for order in (by_size, zigzag):
            if order not in orders:
                orders.append(order)
    best, cost = None, math.inf
    for order in orders:
        for cols in ([False] if ordered else [False, True]):
            width, height = (H,W) if cols else (W,H)
            ideal = math.sqrt(sum(1/r if cols else r for r in ratios)*height/width)
            low, high = math.ceil(n/width), min(n,height)
            center = min(high, max(low, round(ideal)))
            for k in range(max(low, center-3), min(high, center+3)+1):
                for weighted in (False, True):
                    boxes = list(strips(order, ratios, cols, k, weighted))
                    value = quality(boxes, ratios)
                    if value < cost - 1e-6:
                        best, cost = boxes, value
        if not ordered and 2 <= n <= 18 and cost > .012:
            tree = mosaic(order, ratios)
            boxes = list(flatten(tree.tree, 0, 0, W, H))
            value = quality(boxes, ratios)
            if value < cost - .006:
                best, cost = boxes, value
    if best is None or sorted(t[0] for t in best) != original:
        raise ValueError("Unable to place every input")
    return best


def natural(path):
    return [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", path.name.casefold())]


def collect(inputs, dest):
    paths = []
    for path in inputs:
        if path.is_dir():
            paths.extend(sorted((p for p in path.iterdir() if p.is_file()
                         and p.suffix.lower() in FORMATS and p.resolve() != dest), key=natural))
        else:
            paths.append(path)
    if not paths:
        raise ValueError("No images found")
    if any(p.resolve() == dest for p in paths):
        raise ValueError("Output must differ from input")
    if any(p.suffix.lower() in (".heic", ".heif") for p in paths):
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener()
        except ImportError:
            pass
    return paths


def aspect(path):
    try:
        with Image.open(path) as im:
            w,h = im.size
            if im.getexif().get(274) in (5,6,7,8):
                w,h = h,w
            return w/h
    except Exception as exc:
        raise ValueError(f"Cannot read {path} ({exc}). HEIC may need pillow-heif.") from exc


def read_rgb(path):
    try:
        with Image.open(path) as src:
            im = ImageOps.exif_transpose(src)
            if im.has_transparency_data:
                rgba = im.convert("RGBA")
                im = Image.new("RGB", rgba.size, BG)
                im.paste(rgba, mask=rgba.getchannel("A"))
            else:
                im = im.convert("RGB")
    except Exception as exc:
        raise ValueError(f"Failed to decode {path} ({exc})") from exc
    return im


def dimensions(ratio, size=None):
    if size:
        m = re.fullmatch(r"\s*(\d+)\s*[xX×*]\s*(\d+)\s*", size)
        if not m:
            raise ValueError("Use --size WIDTHxHEIGHT")
        w, h = map(int, m.groups())
    else:
        parts = re.split(r"[:：/xX×∶]", ratio.strip())
        if len(parts) != 2:
            raise ValueError("Use --ratio WIDTH:HEIGHT")
        a, b = (Fraction(v.strip()) for v in parts)
        if a <= 0 or b <= 0:
            raise ValueError("Ratio must be positive")
        r = a/b
        w, h = r.numerator, r.denominator
        if max(w,h) <= 4096:
            k = max(1, round(2560/max(w,h)))
            w, h = w*k, h*k
        elif w > h:
            w, h = 2560, max(1, round(2560/r))
        else:
            w, h = max(1, round(2560*r)), 2560
    if min(w,h) < 1 or max(w,h) > 65535 or w*h > 40000000:
        raise ValueError("Choose positive dimensions up to 40 MP and 65535 px per edge")
    return w,h


def partition(w, h, ratio, mode, single):
    """Main rectangle first. Rotate the local coordinate system for wide gaps."""
    vertical = ratio >= w/h
    cross, length = (w,h) if vertical else (h,w)
    primary = max(1, min(length, round(cross/ratio if vertical else cross*ratio)))
    gap = length - primary
    loss = 1 - min(ratio*h/w, w/h/ratio)
    if mode in ("fit", "fill", "blur") or not gap:
        return [(0,0,w,h)], mode if mode != "blur" or gap else "fit"
    if mode == "auto" and not single and loss <= .20:
        return [(0,0,w,h)], "fill"
    # Keep even small differences intact when preserving the full original.
    if gap < 2 or (loss < .055 and mode == "auto"):
        return [(0,0,w,h)], "fit"
    def rect(x,y,u,v):
        return (x,y,u,v) if vertical else (y,x,v,u)
    regions = [rect(0,0,cross,primary)]
    # Two portraits plus a wider detail for common horizontal-to-vertical conversions.
    if .96 <= gap/cross < 1.65 and cross >= 2 and gap >= 2:
        split = round(.54*gap)
        regions.extend([rect(x,primary,u,split) for x,u in edges([1,1],cross)])
        regions.append(rect(0,primary+split,cross,gap-split))
    elif .35 <= gap/cross < .96 and cross >= 2:
        regions.extend([rect(x,primary,u,gap) for x,u in edges([1,1],cross)])
    else:
        count = min(gap, 5, max(1,round(gap/cross)))
        regions.extend([rect(0,primary+y,cross,v) for y,v in edges([1]*count,gap)])
    return regions, "fit"


def salient(im):
    """Low-resolution contrast map. Does not assume edges are faces."""
    thumb = im.convert("L")
    thumb.thumbnail((144,144),Image.Resampling.BILINEAR)
    band = ImageChops.difference(thumb, thumb.filter(ImageFilter.GaussianBlur(2)))
    return band.point(lambda x: min(255, x*5))


def detail_box(im, target, heat, previous, focus, magnify):
    w,h = im.size
    zoom = 1/magnify if magnify else (.70 if max(target/(w/h),(w/h)/target) >= 1.6 else .49)
    cw = max(1,min(w,round(min(w,h*target)*zoom)))
    ch = max(1,min(h,round(min(h,w/target)*zoom)))
    def box(cx,cy):
        x = min(w-cw,max(0,round(cx*w-cw/2)))
        y = min(h-ch,max(0,round(cy*h-ch/2)))
        return x,y,x+cw,y+ch
    if focus is not None:
        return box(*focus)
    def measure(b):
        x,y,r,d = b
        u,v = heat.size
        def energy(l,t,a,b):
            l,t = int(l*u/w),int(t*v/h)
            a,b = max(l+1,round(a*u/w)),max(t+1,round(b*v/h))
            return ImageStat.Stat(heat.crop((l,t,a,b))).mean[0]
        strength = .22*energy(*b) + .78*energy(x+cw*.28,y+ch*.28,r-cw*.28,d-ch*.28)
        penalty = 0
        for l,t,a,bottom in previous:
            overlap = max(0,min(a,r)-max(l,x))*max(0,min(bottom,d)-max(t,y))
            penalty += overlap/min(cw*ch,(a-l)*(bottom-t))
        center = abs((x+r)/w-1)+abs((y+d)/h-1)
        return math.log(5+strength) - 2.6*penalty - .13*center
    return max((box(x/12,y/10) for x in range(1,12) for y in range(1,10)),key=measure)


def decorate(im, w, h, mode):
    lanczos = Image.Resampling.LANCZOS
    if mode == "fill":
        return ImageOps.fit(im,(w,h),method=lanczos)
    scale = min(w/im.width,h/im.height)
    size = max(1,round(im.width*scale)),max(1,round(im.height*scale))
    if abs(im.width*h-im.height*w) <= max(im.width,im.height)*.51:
        return im.resize((w,h),lanczos)
    if mode == "blur":
        small = max(1,w//8),max(1,h//8)
        bg = ImageOps.fit(im,small).filter(ImageFilter.GaussianBlur(max(1,min(small)/12)))
        tile = Image.blend(Image.new("RGB",small,BG),bg,.58).resize((w,h))
    else:
        tile = Image.new("RGB",(w,h),BG)
    tile.paste(im.resize(size,lanczos),((w-size[0])//2,(h-size[1])//2))
    return tile


def compose(paths, args):
    ratios = [aspect(p) for p in paths]
    boxes = layout(ratios,args.ordered)
    sheet = Image.new("RGB",(W,H),BG)
    used, entries = set(), []
    inserts = {key:Path(name) for key,name in args.insert}
    focus = {key:(float(x),float(y)) for key,x,y in args.focus}
    zoom = {key:float(m) for key,m in args.zoom}
    if len(zoom)!=len(args.zoom) or zoom.keys() & inserts.keys() or any(not 1 <= m <= 100 for m in zoom.values()):
        raise ValueError("Use one zoom factor from 1 to 100 per crop slot")
    if any(not 0 <= z <= 1 for xy in focus.values() for z in xy):
        raise ValueError("Focus coordinates must be between 0 and 1")
    if len(inserts)!=len(args.insert) or len(focus)!=len(args.focus) or inserts.keys() & focus.keys():
        raise ValueError("Use at most one override per slot")
    for idx,x,y,w,h in boxes:
        im = read_rgb(paths[idx])
        regions, primary_mode = partition(w,h,ratios[idx],args.mode,len(paths)==1)
        seen, heat = [], None
        for j,(dx,dy,u,v) in enumerate(regions):
            key = f"{idx+1}.{j}"
            entry = dict(slot=key, source=idx+1, xywh=[x+dx,y+dy,u,v])
            if j == 0:
                tile = decorate(im,u,v,primary_mode)
                f = (u/v)/ratios[idx]
                entry.update(kind="original",mode=primary_mode,
                             crop=round(1-min(f,1/f),5) if primary_mode=="fill" else 0)
            else:
                if heat is None:
                    heat = salient(im)
                crop = detail_box(im,u/v,heat,seen,focus.get(key),zoom.get(key))
                seen.append(crop)
                used.add(key)
                if key in inserts:
                    tile = decorate(read_rgb(inserts[key]),u,v,"fill")
                    entry.update(kind="insert")
                else:
                    tile = ImageOps.fit(im.crop(crop),(u,v),method=Image.Resampling.LANCZOS)
                    entry.update(kind="crop",source_box=crop)
            sheet.paste(tile,(x+dx,y+dy))
            entries.append(entry)
    missing = (inserts.keys() | focus.keys() | zoom.keys()) - used
    if missing:
        raise ValueError("Unknown detail slot(s): "+", ".join(sorted(missing)))
    return sheet, entries, min(min(b[3:]) for b in boxes)

def main():
    global W, H, TARGET
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, nargs="*")
    parser.add_argument("--list", type=Path, help="UTF-8, one path per line relative to this file")
    parser.add_argument("-o","--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("auto","details","fill","fit","blur"), default="auto")
    parser.add_argument("--ordered", action="store_true", help="Keep row-major input order")
    canvas = parser.add_mutually_exclusive_group()
    canvas.add_argument("--ratio", default="16:9", help="e.g. 9:16, 21:9, 1:1")
    canvas.add_argument("--size", help="exact pixel dimensions e.g. 1080x1920")
    parser.add_argument("--plan", type=Path, help="Save placement metadata to a new JSON file")
    parser.add_argument("--focus", nargs=3, action="append", default=[], metavar=("SLOT","X","Y"),
                        help="Choose normalized crop center, e.g. 1.1 0.24 0.4")
    parser.add_argument("--zoom", nargs=2, action="append", default=[], metavar=("SLOT","FACTOR"),
                        help="Magnify a detail relative to cover, e.g. 1.1 3")
    parser.add_argument("--insert", nargs=2, action="append", default=[], metavar=("SLOT","IMAGE"),
                        help="Replace a detail only, e.g. 1.2 portrait.png")
    args = parser.parse_args()
    W, H = dimensions(args.ratio,args.size)
    TARGET = W/H
    if args.plan and (args.plan.exists() or args.plan.suffix.lower() != ".json"):
        parser.error("Choose an unused .json plan name")
    dest = args.output.resolve()
    if dest.suffix.lower() not in (".png",".jpg",".jpeg",".webp"):
        parser.error("Choose a PNG, JPEG or WebP output")
    if dest.exists():
        parser.error(f"Choose a new file name. Output already exists: {dest}")
    if args.list:
        args.inputs.extend(args.list.parent / s.strip() for s in
                          args.list.read_text(encoding="utf-8-sig").splitlines() if s.strip())
    paths = collect(args.inputs, dest)
    sheet, entries, smallest = compose(paths,args)
    dest.parent.mkdir(parents=True,exist_ok=True)
    fmt = {".png":"PNG",".webp":"WEBP"}.get(dest.suffix.lower(),"JPEG")
    with dest.open("xb") as out:
        try:
            sheet.save(out, format=fmt, quality=96, subsampling=0)
        except Exception:
            out.close()
            dest.unlink(missing_ok=True)
            raise
    if args.plan:
        args.plan.parent.mkdir(parents=True,exist_ok=True)
        with args.plan.open("x", encoding="utf-8") as out:
            json.dump(dict(size=[W,H],inputs=len(paths),panels=entries),out,indent=2)
    crops = sum(e["kind"]=="crop" for e in entries)
    inserts = sum(e["kind"]=="insert" for e in entries)
    maximum = max(e.get("crop",0) for e in entries)
    print(f"{dest} | {W}x{H} | {len(paths)} originals | {args.mode} | "
          f"max original crop {maximum:.1%} | {crops} details | {inserts} inserts | min tile side {smallest}px")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ZeroDivisionError, Image.DecompressionBombError) as exc:
        sys.exit(str(exc))
