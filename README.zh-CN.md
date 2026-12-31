# FixProof

[English](README.md) · [免登录看真实报告](https://wjy-yimih.github.io/FixProof/#zh/trace) · [下载 v0.3.1](https://github.com/wjy-yimih/FixProof/releases/tag/v0.3.1) · [迭代记录](ITERATION_LOG.md)

**GitHub 上已经合并了修复，应该升级到哪个 PyPI 版本？项目里的其他依赖会不会冲突？**

FixProof 查找最早包含该提交的稳定版，核对 PyPI 的包名与 Python 版本要求，再用 uv 为每个目标环境独立求解。可以直接查一个包，也能把已有的 `requirements.txt` 一起带上。

## 先看三个实例

| 点开报告 | 实测发现 |
| --- | --- |
| [追踪 Requests 的修复](https://wjy-yimih.github.io/FixProof/#zh/trace) | [psf/requests#7328](https://github.com/psf/requests/pull/7328) 最早匹配到 2.34.0。该版本要求 Python 3.10 或以上。3.9 不兼容，3.11 的依赖解析通过。 |
| [修复冲突](https://wjy-yimih.github.io/FixProof/#zh/repair) | 原文件限制 `urllib3<1.20`，Requests 要求 `urllib3>=1.26,<3`。把第 3 行改成 `urllib3<1.27` 后，整份文件在 3.11 和 3.12 上都重新解析通过。 |
| [核对已撤回版本](https://wjy-yimih.github.io/FixProof/#zh/yanked) | 指定 `requests==2.32.0` 可以解析出依赖，但 PyPI 已撤回该版本。工具会告警，也会阻止为该目标生成补丁。 |

这些页面展示[保存的实测记录](reports/showcase.json)。点击「自己试算」可以生成本机命令。表单只在浏览器中处理，页面不会上传输入内容。每份报告都可以查看证据、复制复核命令、导出 JSON。

## 运行一次新核查

准备好 [uv](https://docs.astral.sh/uv/getting-started/installation/) 和 Git 后，在 PowerShell、Bash 或 zsh 运行下面一行。

```sh
uvx --python 3.11 --from git+https://github.com/wjy-yimih/FixProof.git@v0.3.1 fixproof 'psf/requests#7328 Python 3.9 and 3.11' --html fixproof-report.html
```

打开当前目录下的 `fixproof-report.html`，点击右上角「中文」。新核查要联网，生成的报告可以离线查看。无需登录 ASI:One 或填写大模型密钥。

如果已将仓库克隆到本地，可以在 Python 3.11 或以上的虚拟环境中安装，然后连续试几次。

```sh
python -m pip install .
fixproof 'requests==2.34.0 Python 3.11' --follow-up 'add constraint urllib3<1.20'
fixproof 'httpx==0.28.1 anyio<5 Python 3.11 and 3.12 windows' --json
```

支持 1 至 4 个 Python 目标版本，范围是 3.7 到 3.15。默认平台是 Linux x86-64。添加 `windows` 可以检查 Windows x64，添加 `macos` 可以检查 Apple Silicon。

## 检查已有依赖并导出补丁

从仓库根目录运行下列命令，使用[示例文件](examples/requirements.txt)复现冲突。

```sh
fixproof 'psf/requests#7328 Python 3.11 and 3.12' -r examples/requirements.txt --patch fixproof-change.patch --html fixproof-plan.html
git apply --check --directory=examples fixproof-change.patch
```

第一条命令会在所有目标环境复核通过后写出补丁。第二条只检查补丁能否应用。两条都不修改原文件。报告和补丁都需要使用未占用的输出文件名。

检查自己的项目时，把 `-r` 后面的路径换成自己的文件。也可以直接用公开的 GitHub 文件链接。读取公开文件有独立的 15 秒时限。首选入口在 5 秒内没有完成读取，或出现临时网络错误时，会通过 GitHub 文件内容接口再尝试一次。读取成功后才开始计算依赖核查的时限。

```sh
fixproof 'requests==2.34.0 Python 3.11 and 3.12' -r https://github.com/wjy-yimih/FixProof/blob/v0.3.1/examples/requirements.txt --json
```

- 目标包必须在文件里单独占一行。工具先按请求选定目标版本，保留其余依赖，再尝试固定目标版本和调整至多一条冲突限制。每个环境都要复核整份新文件，才会写出补丁。
- 支持 UTF-8 编码的 `.txt` 或 `.in` 文件，最多 64 KiB、50 个公开 PyPI 依赖。保留注释和换行。遇到重复包、额外功能、条件标记、私有源、嵌套引用、哈希锁定或续行会停止，避免漏掉限制。
- 补丁中的路径只包含文件名。原文件在子目录时，用 `git apply --check --directory=目录名` 检查。审阅变更后，再运行自己的项目测试。
- 仅使用公开依赖。执行命令会向公共服务查询包名。报告中含依赖信息，补丁可能包含相邻注释。对外分享前请检查内容。

## 接入持续集成

```sh
fixproof 'requests==2.34.0 Python 3.11 and 3.12' -r requirements.txt --check --json
```

`--check` 按新目标版本与原文件中其余依赖的兼容性返回退出码。只要原限制冲突，就算后来验证了修复建议，仍返回 `1`。

| 退出码 | 解释 |
| --- | --- |
| `0` | 所有请求的环境都通过，目标版本未被撤回 |
| `1` | 依赖冲突、解释器不兼容、未合并、未发版或目标版本被撤回 |
| `2` | 参数、文件读取或输出错误 |
| `3` | 证据不完整、网络故障、超时或无法确定解析结果 |

默认运行以展示报告为主。显式请求补丁但校验被阻止时，也会返回非零退出码。

## 能证明什么

GitHub 核查最多查看 50 个 Release，并做 9 次提交祖先比对。仅靠提交历史不能排除其他分支移植、后续回退或构建产物差异。uv 禁用源码构建，不安装、不运行目标包。仅发布源码的包会返回未决状态。**依赖解析通过不保证运行正常，也不构成安全审计。**

[聊天入口](https://asi1.ai/ai/fixproof)需要登录。文件补丁和 HTML 导出属于命令行功能。开发与测试步骤见[英文说明](README.md#reproduce-and-develop)。
