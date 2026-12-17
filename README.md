# pykit

> 零依赖 Python 工具箱 —— 一个入口，多个子命令。

把原本分散的独立小工具归并成一个包：`pykit <子命令>`。

## 子命令

| 子命令 | 来源仓库 | 说明 |
|---|---|---|
| `pykit codec` | codec | base64 / hex / url 编解码，宽容输入、格式自动检测 |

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
