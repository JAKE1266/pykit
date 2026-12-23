# pykit

> 零依赖 Python 工具箱 —— 一个入口，多个子命令。
>
> 全部项目索引（可按主题筛选、搜索）：<https://jake1266.github.io/portfolio-site/>

> **English quick start** — Zero-dependency Python (3.9+) toolbox with 18 subcommands in one package:
> `pykit <command>` — `codec` (base64/hex/url), `unitconv` (units), `datecalc` (date math), `hexview`, `wordwrap` (CJK-aware width), `passgen` (passwords + entropy), `namecase` (snake/camel/kebab), `jsonfmt` (JSON format/get), `envcheck`, `checksum` (sha256), `colortool` (hex/rgb/hsl + WCAG), `ipcalc` (subnet calc), `csv2md`, `zhnum` (Chinese numerals), `diff-mini`, `cron-mini`, `toml-checker`, `wordfreq`.
>
> ```bash
> pip install git+https://github.com/JAKE1266/pykit.git
> pykit codec b64 encode hello       # aGVsbG8=
> pykit unitconv 100 cm m            # 100 cm = 1 m
> ```
>
> Pure standard library, 345 tests, MIT license. Full project index: https://jake1266.github.io/portfolio-site/

把原本分散的独立小工具归并成一个包：`pykit <子命令>`。

## 子命令

| 子命令 | 来源仓库 | 说明 |
|---|---|---|
| `pykit codec` | codec | base64 / hex / url 编解码，宽容输入、格式自动检测 |
| `pykit unitconv` | unitconv | 单位换算（七类 40+ 单位） |
| `pykit datecalc` | datecalc | 日期加减 / 差值 / 工作日 / 星期 |
| `pykit hexview` | hexview | 十六进制查看（文件 / 管道、范围读取） |
| `pykit wordwrap` | wordwrap | 按显示宽度换行（中文 2 列、组合字符不拆） |
| `pykit passgen` | passgen | 密码 / 口令短语生成，熵估算 |
| `pykit namecase` | namecase | 命名风格互转 snake/camel/Pascal/kebab/UPPER |
| `pykit jsonfmt` | jsonfmt | JSON 校验与格式化（行列报错、美化/压缩/排序、点路径取值） |
| `pykit envcheck` | envcheck | `.env` 校验（重复键、命名规范、必填键、环境比对） |
| `pykit checksum` | checksum | 校验和清单生成与校验（sha256sum 兼容） |
| `pykit colortool` | colortool | 颜色换算与对比度（hex/rgb/hsl、WCAG） |
| `pykit ipcalc` | ipcalc | 子网计算（IPv4/IPv6、切分、包含判断） |
| `pykit csv2md` | csv2md | CSV → Markdown 表格（分隔符嗅探、安全转义） |
| `pykit zhnum` | zhnum | 中文数字转换（数字↔中文、大写、金额） |
| `pykit diff-mini` | diff-mini | 文本对比（统一/并排/词级标注） |
| `pykit cron-mini` | cron-mini | cron 表达式解析与调度计算 |
| `pykit toml-checker` | toml-checker | TOML 校验与结构摘要（schema 校验、点路径取值） |
| `pykit wordfreq` | wordfreq | 中英混排词频统计（中文单字+双字组合） |

## 快速开始

```bash
git clone https://github.com/JAKE1266/pykit.git
cd pykit
PYTHONPATH=src python -m pykit --list

# 或安装后
pip install .
pykit codec b64 encode "hello"      # aGVsbG8=
pykit codec hex encode "hello"      # 68656c6c6f
pykit codec detect "aGVsbG8="       # [base64] hello
```

## 用法

```bash
pykit <子命令> [参数...]
pykit --list
pykit <子命令> --help
```

子命令保持原工具的完整参数和输出。

## 测试

```bash
PYTHONPATH=src python -m unittest discover -s test
```

## License

MIT
