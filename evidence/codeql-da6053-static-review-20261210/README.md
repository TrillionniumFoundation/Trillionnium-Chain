# Fixed-head CodeQL static review: portable evidence

本包保存提交 **`da605300b1c8c6810b27805236e3aedb00a3c519`** 的 **1048 条 Rust、6 条 Python** 原始 CodeQL 结果及完整静态归类。它解决原件、逐项审阅和固定源码对应关系的可复查性问题；不将分类完成计作漏洞关闭、测试执行、生产安全或共识资格。

没有改动查询、GitHub 告警、sole plan、协议代码或任何 qualification 配置。原始归类中的 OPEN、范围限制、失败／未执行状态和身份字段保持原字节。后续提交不被冒充为这两次扫描的受测源码。

## 原始身份与来源

| 项目 | 身份 |
|---|---|
| 受测 source commit | `da605300b1c8c6810b27805236e3aedb00a3c519` |
| 受测 source tree | `5553b8d4917c587bb56f66e5d5cb96c27bdab2f7` |
| CI event commit | `1ec954b2a9dc763ff9884db6ab11cac75cdf866b`，与 source commit 分开保存 |
| Workflow run | [48513754553](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/48513754553) |
| Rust head artifact | `16396439693`；API digest 与保留的 ZIP SHA-256 相符 |
| Python head artifact | `16394074108`；API digest 与保留的 ZIP SHA-256 相符 |
| 原 TRIAGE 大小 | `6,878,489` 字节 |
| 原 TRIAGE SHA-256 | `3ea28c4fa4a6a8784bc80081c0fb4b51517cf8e9b4d829817fcbe6bb1b99058e` |

[原始完整 GitHub 插件响应](original-codeql-artifact-api-response.json)保留本轮早前取得的 artifact metadata。响应中还有其他 source kind，它们只是未删改的来源上下文，**不混入本次 head 归类**。缺失的 fetch 时间没有补写；API 内 artifact 的 created/updated 时间也没有冒充 fetch 时间。

两份原始 ZIP 总共包含 26 个完整成员：两份完整 SARIF、source-before/after 原件与日志、step outcomes、原始 tracked/status/diff 空记录。reader 逐成员检查字节数与哈希，核对前后源码一致、source kind 为 head、扫描 upload 为 never，并区分扫描成功与目标项目测试执行。[MANIFEST.json](MANIFEST.json)保存全部相对路径和对应身份。

## 文件组成

| 文件 | 保留内容 |
|---|---|
| [TRIAGE.json.gz](TRIAGE.json.gz) | 无损压缩的原始 1054 条完整归类；解压字节与上表一致 |
| [original-review-support.zip](original-review-support.zip) | 原审阅的其他 7 个文件逐字节保留，包括原 README、文件哈希、收据和当时分析程序 |
| [codeql_rust_head_da6053.zip](codeql_rust_head_da6053.zip) | 原 API 下载的 Rust ZIP，不重新打包、不改 SARIF |
| [codeql_python_head_da6053.zip](codeql_python_head_da6053.zip) | 原 API 下载的 Python ZIP，不重新打包、不改 SARIF |
| [original-codeql-artifact-api-response.json](original-codeql-artifact-api-response.json) | 未删改的完整原 API 响应 |
| [verify_evidence.py](verify_evidence.py) | 当前使用的相对路径只读 reader |
| [SOURCE_CORRESPONDENCE.json](SOURCE_CORRESPONDENCE.json) | 新 reader 对原件与固定 Git 源码的实际校验收据 |
| [FILES.json](FILES.json) | 包内其他文件的完整大小／SHA-256 清单；该清单自身不自引用 |

原始 support archive 中的旧程序和 README 仍含当时的主机路径。这些是保留的历史材料，不是新 reader 的输入路径或执行入口；本包不会执行它们。无需解压到旧主机目录，也无需安装被审阅项目的依赖。

## 逐项分类与边界

| 类别 | 数量 |
|---|---:|
| 当前 Rust 测试上下文：实际 test gate／Cargo test target／父 mod 链 | 1014 |
| 生产 JSON 边界逐处审阅 | 14 |
| 生产全量覆盖 buffer initializer 的静态误报证据 | 3 |
| 可执行开发例，保留 OPEN | 4 |
| Rust 归档／研究，保留 OPEN | 13 |
| Python 归档／研究的输入、输出或 fixture 范围，保留 OPEN | 6 |
| **总计** | **1054** |

每条保留 rule、原数组 index、完整 region、fingerprints、原 result JSON 哈希、源码 Git blob／SHA-256、支持性片段和范围限制。17 组同 rule/path/startLine 的多条 result 没有去重。126 个主位置源码文件全部可读。

测试归类不是按文件名豁免。它有真实 `#[test]`、`cfg(test)`、Cargo manifest 或父 `mod` 证据；但词法和普通模块图不等于 rustc 宏展开的完备可达性证明，也不证明测试实际运行或所有 fixture 都无敏感内容。依据分别为 [Rust test 属性](https://doc.rust-lang.org/reference/attributes/testing.html)、[Cargo target 规则](https://doc.rust-lang.org/cargo/reference/cargo-targets.html#tests)和 [Rust 模块规则](https://doc.rust-lang.org/reference/items/modules.html)。

14 个生产 JSON 位置没有合并成“全部先验签”：PQ response 有解析前验签；V2/V3 cookie 和 final response 有有界解析后的上下文／签名检查；ready、legacy error probe、传统 RPC 和 history Page 各自保留实际边界。传统未认证 Value 没有因此获得共识或业务身份真实性。三处零数组则有完整覆盖后才返回的直接证据，不是固定私钥。更详细的逐条说明保留在原 TRIAGE 与原 README 中。

## 复核方法

需要 Python 3.11 或更新版本、Git，以及本地已有固定 da6053 对象的 checkout。在仓库根运行：

```text
python3 evidence/codeql-da6053-static-review-20261210/verify_evidence.py
```

reader 首先检查完整文件清单及文件哈希，再根据自身位置读取包内相对路径，默认从本仓库的 Git object database 读取固定提交。它不使用当前 HEAD 或工作区文件代替 da6053，也不从原 TRIAGE 中读取旧的绝对路径。Git 对象缺失时直接失败，不自动联网补取。

若把整个证据目录复制到别处，可以显式指定已有对象的 checkout：

```text
python3 /path/to/evidence/verify_evidence.py --repository /path/to/Trillionnium-Chain
```

reader 仅调用 `git --no-replace-objects ... rev-parse` 和 `cat-file --batch` 读取固定对象；不导入任何项目模块，不运行 Cargo、模型、研究程序、目标测试或网络请求。ZIP／gzip 在内存中按界限读取，不将原件成员写到主机路径。

实际新校验结果为：**1054 条 exactly-once 原始结果、1434 个 Git blobs、1050 段引文、1014 条测试上下文、26 个原始 ZIP 成员、8 个原审阅文件均通过身份与对应关系检查**。原 GitHub API digest、run ID、source/event commit 区分也已核验。复核已从仓库外的工作目录运行，默认仓库定位仍成立。

`SOURCE_CORRESPONDENCE.json` 的 PASS 只对应上述静态证据检查。`qualification=false`、`target_code_executed=false`、零 GitHub alert mutations 和未改查询同时保留；这些限制不会因为 evidence 包进入仓库而改变。
