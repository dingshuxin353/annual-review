"""Build a self-contained annual review. File inputs are relative to review.json."""
import argparse
import base64
import html
import json
import math
import os
from pathlib import Path
import sys
from datetime import date
from metrics import profile

ASSETS = Path(__file__).resolve().parent.parent / "assets"
ART = ("book", "film", "moon", "orbit", "knight", "sea", "mail")
SOURCES = ("sessions", "usage", "files", "interview", "projects", "memory")
OUTPUTS = ("web", "cards", "both")
MODES = ("off", "private", "selected")


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def check(test, why):
    if not test:
        raise ValueError(why)


def field(obj, key, required=False, limit=1500):
    s = obj.get(key, "")
    check(isinstance(s, str) and (not required or s.strip()) and len(s) <= limit,
          f"请检查 {key} 字段，需要{'非空' if required else ''}文本，最多 {limit} 字")
    return s.strip()


def choice(obj, key, values, default=None):
    v = obj.get(key, default)
    check(v in values, f"{key} 请选择 " + "、".join(values))
    return v


def local(root, relative):
    path = (root / relative).resolve()
    check(relative and not Path(relative).is_absolute() and path.is_relative_to(root) and path.is_file(),
          f"需要在 {root.name} 目录内指定文件，使用相对路径。请检查 {relative}")
    return path


def photo(root, obj, public):
    check(isinstance(obj, dict), "photo 应包含 file、alt 和可选的 masks")
    if public:
        check(obj.get("approved") is True, "分享照片需要逐张选定，请先审核公开副本")
    folder = root / ("public-images" if public else "private-images")
    check(not folder.is_symlink(), "照片目录需要使用真实文件夹")
    path = local(folder, field(obj, "file", True))
    check(path.stat().st_size < 20*1024*1024, "请先把照片另存为适合网页的大小")
    raw = path.read_bytes()
    if raw[:3] == b"\xff\xd8\xff":
        kind = "jpeg"
    elif raw.startswith(b"\x89PNG\r\n\x1a\n"):
        kind = "png"
    elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        kind = "webp"
    else:
        raise ValueError("照片需要使用 JPG、PNG 或 WebP")
    if public:
        check(not any(tag in raw for tag in (b'Exif\0\0', b'EXIF', b'eXIf', b'xmpmeta', b'iTXt', b'tEXt')),
              "分享照片含有附加信息，请提供移除元数据后的副本")
    masks = obj.get("masks", [])
    check(isinstance(masks, list), "masks 应为区域列表")
    check(not public or not masks, "分享照片请先永久遮挡敏感区域，确认公开副本后再使用。")
    for region in masks:
        check(isinstance(region, list) and len(region) == 4 and
              all(type(n) in (int,float) and 0 <= n <= 1 for n in region),
              "遮挡区域需要使用 0 到 1 之间的相对坐标")
        x, y, w, h = region
        check(w*h > 0 and x+w <= 1 and y+h <= 1, "遮挡区域超出照片")
    return dict(alt=field(obj, "alt", True, 90), masks=masks,
                src=f"data:image/{kind};base64,"+base64.b64encode(raw).decode("ascii"))


def compile_book(file):
    root = file.resolve().parent
    config = read(file)
    year = config["year"]
    check(type(year) is int and 1000 <= year < 9999, "年份无效")
    options = config["options"]
    output = choice(options, "output", OUTPUTS)
    mode = choice(options, "photos", MODES, "off")
    sources = options.get("sources")
    check(isinstance(sources, list) and sources and all(s in SOURCES for s in sources),
          "请先按照授权填写 options.sources")
    excluded = options.get("exclude", [])
    check(isinstance(excluded, list) and all(isinstance(i, str) and i.strip() for i in excluded),
          "exclude 需要排除项列表")
    custom = config.get("facts", {})
    def fact(k, public=False):
        obj = custom[k]
        if public:
            check(obj.get("share") is True, f"指标 {k} 未选用于分享")
        out = dict(label=field(obj,"label",True,22), value=field(obj,"value",True,23), unit=field(obj,"unit",False,18))
        if not public:
            out["note"] = field(obj,"note")
        return out

    account = None
    def usage(public):
        nonlocal account
        check("usage" in sources, "未选择用量来源，请移除用量页和用量卡片")
        spec = config["usage"]
        if public:
            check(spec.get("share") is True, "尚未允许在分享图使用汇总数字")
        if account is None:
            account = profile(read(local(root,field(spec,"file",True))), year, field(spec,"source",True,60))
        if public:
            check(account["facts"], "没有用量汇总时，请改用已核对的自选指标制作分享图")
            return {"facts":account["facts"], "source":account["source"]}
        return account

    def art(obj, public=False):
        result = {"art":choice(obj, "art", ART, "book")}
        if "photo" in obj:
            check(mode == "selected" if public else mode in ("private","selected"),
                  "照片范围与当前选择冲突，请移除相关 photo 字段并重排内容")
            result["photo"] = photo(root, obj["photo"], public)
        return result

    book = {"year":year}
    if output in ("web","both"):
        intro = config["intro"]
        book["name"] = field(config,"name",False,30)
        book["intro"] = dict(lead=field(intro,"lead",False,120), title=field(intro,"title",True,88),
                             body=field(intro,"body",False,230))
        pages = book["pages"] = []
        for row in config["pages"]:
            kind = choice(row,"kind",("story","letter","compare","chart","usage","metrics"),"story")
            page = dict(kind=kind,chapter=field(row,"chapter",True,16),title=field(row,"title",True,86),
                        lead=field(row,"lead",False,110),body=field(row,"body",False,1800),**art(row))
            if kind == "usage":
                page["profile"] = usage(False)
            if kind == "metrics":
                page["facts"] = [fact(k) for k in row["facts"]]
                check(1 <= len(page["facts"]) <= 6,"一页放 1 到 6 个指标")
            if kind == "compare":
                page["items"] = [dict(label=field(i,"label",True,24),text=field(i,"text",True,520)) for i in row["items"]]
                check(2 <= len(page["items"]) <= 8, "对照页需要 2 到 8 个选项")
            if kind == "chart":
                page["unit"] = field(row,"unit",False,16)
                items = page["items"] = []
                for i in row["items"]:
                    v = i["value"]
                    check(type(v) in (int,float) and math.isfinite(v) and v >= 0, "柱状图需要非负数字")
                    items.append(dict(label=field(i,"label",True,12),value=v,note=field(i,"note",False,250)))
                check(1 <= len(items) <= 12, "柱状图每页放 1 到 12 项")
            check("photo" not in page or kind in ("story","compare","letter"), "照片适用于故事、对照和信件")
            pages.append(page)
        check(pages, "网页至少需要一页正文")
    if output in ("cards","both"):
        cards = book["cards"] = []
        for item in config["cards"]:
            data = dict(title=field(item,"title",True,14), headline=field(item,"headline",True,58),
                        caption=field(item,"caption",True,74), **art(item, True))
            if item.get("usage") is True:
                check("facts" not in item, "同一张卡使用用量或自选指标中的一种")
                data.update(usage(True))
            elif item.get("facts"):
                data["facts"] = [fact(k, True) for k in item["facts"]]
                check(len(data["facts"]) <= 5, "每张图最多放五项指标")
                data["source"] = field(item,"source",False,55)
            cards.append(data)
        check(1 <= len(cards) <= 9, "请选择 1 至 9 张分享图")
        book["signature"] = field(config,"signature",False,12) or "年度回顾"
    def visible_text(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for k,v in value.items():
                if k not in ("src", "art", "kind", "levels", "masks"):
                    yield from visible_text(v)
        elif isinstance(value, list):
            for v in value:
                yield from visible_text(v)

    for text in visible_text(book):
        check(not any(word.casefold() in text.casefold() for word in excluded),
              "检测到排除词，请核实文字和指标")
    return book


def create_page(book):
    gallery = "cards" in book
    web = "pages" in book
    has_photo = any("photo" in p for p in book.get("pages",[])+book.get("cards",[]))
    def asset(name):
        return (ASSETS / name).read_text(encoding="utf-8")
    title = ("写给"+(book.get("name") or "你") if web else "年度分享图")+" · "+str(book["year"])
    css = asset("page.css") + ("\n"+asset("album.css") if gallery else "")
    scripts = ["core","math","motifs"]
    if has_photo:
        scripts.append("photo")
    if web:
        scripts.append("reader")
    if gallery:
        scripts.extend(["cards","album"])
    layout = asset("reader.html") if web else ""
    if gallery:
        layout += asset("album.html")
    code = "\n".join(asset(n+".js") for n in scripts)
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; base-uri 'none'; form-action 'none'">
<title>{html.escape(title)}</title><style>{css}</style></head>
<body>{layout}<script type="application/json" id="book">{dump(book)}</script>
<script>{code}</script></body></html>"""


def init(args):
    root = args.project
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    opts = {"sources":args.sources, "output":args.output,"photos":args.photos,"exclude":[]}
    obj = {"year":args.year,"options":opts}
    if args.output != "cards":
        obj.update(name="", intro={"title":""}, pages=[])
    if args.output != "web":
        obj["cards"] = []
    with (root/"review.json").open("x",encoding="utf-8") as f:
        f.write(json.dumps(obj,ensure_ascii=False,indent=2)+"\n")
    (root/"private").mkdir(mode=0o700,exist_ok=True)
    print(root/"review.json")


def build(args):
    book = compile_book(args.file)
    target = args.out
    target.mkdir(parents=True,mode=0o700,exist_ok=False)
    if "pages" in book:
        (target/"index.html").write_text(create_page(book),encoding="utf-8")
        print(f"私人网页共 {len(book['pages'])} 页正文",target/"index.html")
    if "cards" in book:
        public = {k:book[k] for k in ("year","signature","cards")}
        album = create_page(public)
        (target/"cards.html").write_text(album,encoding="utf-8")
        print(f"可保存 {len(book['cards'])} 张分享图",target/"cards.html")
        if not args.manual:
            from export_cards import export
            export(album,target,len(book["cards"]),args.browser)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    new = sub.add_parser("init", help="在本次回顾的工作目录新建 review.json")
    new.add_argument("project",type=Path)
    new.add_argument("--year",type=int,default=date.today().year)
    new.add_argument("--sources",nargs="+",choices=SOURCES,required=True)
    new.add_argument("--output",choices=OUTPUTS,default="web")
    new.add_argument("--photos",choices=MODES,default="off")
    new.set_defaults(action=init)
    make = sub.add_parser("build",help="校验并生成离线文件，输出到新目录")
    make.add_argument("file",type=Path)
    make.add_argument("--out",type=Path,required=True)
    make.add_argument("--manual",action="store_true",help="仅由网页按钮导出图片")
    make.add_argument("--browser",help="Chrome、Chromium 或 Edge 可执行文件位置")
    make.set_defaults(action=build)
    args=parser.parse_args()
    try:
        destination = args.project if args.command == "init" else args.out
        check(not destination.resolve().is_relative_to(ASSETS.parent), "工作目录及成品请放在 Skill 目录之外")
        args.action(args)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError) as exc:
        sys.exit(f"请检查回顾设置或文件。{exc}")


if __name__=="__main__":
    main()
