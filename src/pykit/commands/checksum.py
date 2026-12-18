"""checksum 命令行入口。

::

    checksum gen backup.zip notes.txt -a sha256 -o checksums.sha256
    checksum verify checksums.sha256
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .. import __version__
from ..checksum_manifest import (file_digest, format_manifest_line, parse_manifest_text,
                            verify_manifest)


def cmd_gen(args) -> int:
    try:
        entries = []
        for path in args.paths:
            digest = file_digest(path, args.algo)
            entries.append({"path": path, "algo": args.algo, "digest": digest})
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1

    text = "\n".join(format_manifest_line(e["digest"], e["path"]) for e in entries)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(f"[OK] 已生成 {len(entries)} 条清单 → {args.output}")
        return 0
    if args.json:
        print(json.dumps({"algo": args.algo, "count": len(entries),
                          "entries": entries}, ensure_ascii=False, indent=2))
        return 0
    print(text)
    return 0


def cmd_verify(args) -> int:
    file = Path(args.manifest)
    if not file.is_file():
        raise FileNotFoundError(f"清单文件不存在:{file}")
    entries = parse_manifest_text(file.read_text(encoding="utf-8-sig"))
    if not entries:
        raise ValueError(f"清单文件为空:{file}")

    report = verify_manifest(entries)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    for item in report["missing"]:
        print(f"[缺失] {item['path']}")
    for item in report["failed"]:
        print(f"[!!] {item['path']}\n     预期 {item['expected']}\n     实际 {item['actual']}")
    if report["ok"]:
        print(f"[OK] 全部通过:{report['checked']} 个文件")
    else:
        passed = report["checked"] - len(report["failed"])
        print(f"[--] 已校验 {report['checked']} 个,其中 {passed} 个通过、"
              f"{len(report['failed'])} 个失败、{len(report['missing'])} 个缺失")
    return 0 if report["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="checksum",
        description="checksum —— 零依赖的批量校验和工具:"
                    "生成 sha256sum 兼容清单并逐条校验(sha256/sha1/md5)",
    )
    parser.add_argument("--version", action="version",
                        version=f"checksum {__version__}")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("gen", help="为一批文件生成校验和清单")
    p.add_argument("paths", nargs="+", metavar="文件", help="目标文件(可多个)")
    p.add_argument("-a", "--algo", default="sha256",
                   choices=("sha256", "sha1", "md5"), help="算法(默认 sha256)")
    p.add_argument("-o", "--output", default=None, metavar="文件",
                   help="清单保存路径(缺省打印到 stdout)")
    p.add_argument("--json", action="store_true", help="以 JSON 输出")
    p.set_defaults(func=cmd_gen)

    p = sub.add_parser("verify", help="校验清单文件(逐条重新计算)")
    p.add_argument("manifest", help="清单文件(sha256sum 兼容格式)")
    p.add_argument("--json", action="store_true", help="以 JSON 输出")
    p.set_defaults(func=cmd_verify)

    return parser


def _configure_standard_streams() -> None:
    for stream, errors in ((sys.stdin, "strict"), (sys.stdout, "replace"),
                           (sys.stderr, "replace")):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=errors)


def main(argv=None) -> int:
    _configure_standard_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\n已取消。")
        return 130
    except BrokenPipeError:
        return 0
    except (ValueError, TypeError, FileNotFoundError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
