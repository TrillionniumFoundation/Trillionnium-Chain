# ML-DSA 0.1.3 实际候选：原生验证检查点

本检查点仅覆盖依赖候选和本次普通验证。四项普通签验与密码学 crate 的严格 Clippy 已实际通过；全工作区格式检查在补齐原有模块后独立通过。原四消费者 macOS 联合编译失败仍保留，后续 DA 平台修复必须使用独立提交验证。生产、共识、FinalUse 和完整抗量子资格均为 false。

## 真实源码与依赖

| 身份 | 实际值 |
|---|---|
| 基线 commit | `948770dc3cc30e242afe8981d6940780ee961784` |
| Mac 执行 commit | `b96732a64989089fa2579e075025da82f9ec3f0e` |
| 实际 tree | `65d4b5fcd6fedf82964c3315ca72913adf55ae35` |
| Cargo.lock SHA256 | `b255badd8a690bde171450f1a25449085411ffad53c8b72b21b507585431cea8` |
| 原 metadata SHA256 | `d6f92072950ad588580cf95fd60a8bac6ccab6c9578d2e0a37cf44a291f41f98` |
| 1885 文件冻结清单 SHA256 | `9e5ff4414ae1e7efb40c53afd8ad4830ad80f28af3139d522d64cb82a1f39324` |
| 六文件补丁 SHA256 | `f009f7d5d8ce294ee63438f5d902dc351593de5b9d7a75a62b630e2a69744db3` |

四个 manifest 的 ml-dsa 精确 pin 从 =0.1.1 升为 =0.1.3：trnm-crypto-primitives、trnm-protocol、trnm-data-availability、trnm-mvcc-fee；后三者的直接引用位于 dev-dependencies。根 Cargo.toml 的既有测试 profile selector 同步到 ml-dsa:0.1.3 与 module-lattice:0.2.6，断言和 overflow-checks 未关闭。实际签名者原来已经使用 fallible try_sign，本候选不改签名调用 API。

Cargo 实际解析 188 个锁定包：ml-dsa 0.1.1→0.1.3、ctutils 0.4.6→0.4.9、module-lattice 0.2.3→0.2.6；还真实增加 block-buffer/digest/sponge-cursor 的 zeroize 依赖边。不是手工替换三个版本号拼成锁文件。新 lock 与 ROG 先前实际解析所得 lock 恰好一致，但 Mac 是独立执行。

官方 ml-dsa-0.1.3.crate 为 56523 字节，SHA256 38e28827319205698f363692c269e81a627ed8a4817b0e2e94e26a062c39614f。ctutils-0.4.9.crate 为39270字节，SHA256 46e5308b8efe0682b61acf9a49226e64aadfad52dfe9d6e21566550b0bc3ae13；module-lattice-0.2.6.crate 为30759字节，SHA256 fd2d44726fa99101900dbaee1ee3821fecffe3eac435ac75ffa18be3a538e8aa。三个包均由官方 static.crates.io 原 URL 返回HTTP200并对照实际 sparse-index记录核验完整SHA；原URL/ETag/Last-Modified/耗时与官方索引原记录保存在prepare-evidence02.tar.gz。

## 源码、平台和执行绑定

实际平台 aarch64-apple-darwin，Rust1.96.0；绝对cargo/rustc/rustfmt/cargo-clippy路径及二进制SHA均保存。使用私有CARGO_HOME、私有target、CARGO_BUILD_JOBS=2、锁定离线依赖与明确总deadline；不宣称macOS执行了Linux cgroup CPU/内存配额。

原始cargo metadata --locked --offline --manifest-path trillionnium/Cargo.toml --format-version 1 --filter-platform aarch64-apple-darwin输出691782字节：26个workspace members、132个实际resolve nodes。原argv顺序/cwd/target和root manifest、lock、26成员manifest共28个输入SHA保留，不用x86标签代替Mac身份。metadata gzip为52989字节，SHA256 76a2f04d3f6345985e9888b4a27e7fda421d633a2eb2de667629fbc9abe9ccc2。

原生前置独立读取实际commit的ls-tree及cat-file --batch，对1885路径逐项校验mode/type/OID、大小、SHA和工作区字节；clean status没有代替对象读回。resolver显示ml-dsa zeroize→shake zeroize；实际默认运行时和测试编译发出的精确package_id compiler-artifact也包含zeroize。这不是完整compiler-unit图、常数时间或物理内存擦除证明。

## 原始任务与实际结果

| 任务 | 原 job ID | 原结果 |
|---|---|---|
| Mac prepare05 | 1a260c2af96-10ced-4db5 | 源投影完成；网络Cargo update达到100.009秒上界，exit2；无测试 |
| offline diagnosis01 | 1a260c637ee-10ced-4dea | 诊断进程exit0，内部Cargo exit101；新归档缺席导致冲突，旧lock未变 |
| Mac prepare06 | 1a260c8c0f6-10ced-4e09 | 补3个实际官方缺项后Cargo离线更新/fetch/正常commit/metadata通过，exit0 |
| Mac native01 | 1a260ca00ab-10ced-4e27 | crypto runtime check 18.551秒PASS；四消费者check 12.875秒后2处E0599，总体exit2、0测试 |
| Mac native02 | 1a260ccbf6b-10ced-4e5b | crypto编译、4/4签验、crypto全targets严格Clippy PASS；随后fmt缺根模块，总体仍exit2 |
| Mac format03 | 1a260d05e6a-10ced-4e99 | sparse-checkout add不接受--no-cone，exit2；fmt未执行，保留原错误 |
| Mac format04 | 1a260d142cf-10ced-4eb0 | 沿已有non-cone模式补原始模块，全workspace fmt --check PASS，exit0、0测试 |

全部终态已正式读回，输出完整且耐久。没有把prepare06覆盖prepare05，也没有把native02或format03原失败改成通过。native02编译清单有234项，仅执行以下4项；没有把编译数当通过数：

- `pq_auth::tests::default_backend_authenticates_all_six_purposes_and_every_bound_field`：PASS。
- `pq_candidate::tests::fips_lengths_categories_and_bounded_messages_match_both_candidates`：PASS。
- `pq_candidate::tests::deterministic_candidate_seeds_have_no_implicit_key_or_nonce_source`：PASS。
- `pq_profile_auth::tests::real_complete_multisignatures_verify_in_both_candidates_but_cannot_activate`：PASS。

每项实际输出均为1 passed、0 failed、0 ignored，使用实际测试二进制按--exact单独执行。二进制7433288字节，SHA256 `4374277a72a75c7a909f53fb5f80804fc85a8ee2e3ae0a9c5ba33ce4fd2b9982`。测试编译36.241秒；crypto全targets Clippy -D warnings实际3.260秒通过；format04实际5.699秒通过。这里的任务耗时不当作吞吐量或侧信道实验。

native01错误位于trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel/setup.rs:55：macOS不存在SocketFlags::NONBLOCK和CLOEXEC。没有删消费者、放宽gate或在b967里改变socket语义。

fmt缺项为b967原已跟踪tests/fuzz/fuzz_targets/support/work_certificate.rs：blob a6f8add4f4cf1a45874dcb061b96475709934fb1，5559字节，SHA256 2aa0c14985dbadcfd341da9d6a9a1658fad6bad48d6334ee8a49db0c22a85a60。只用正常Git pack导入原对象并检出供rustfmt解析；没有运行fuzz/漏洞复现或改内容。format04读回1885原文件+1附加模块，HEAD和内容未变。

## ROG原身份正式调和

ROG链路不可达期间原任务只能保持UNKNOWN。链路恢复后仅按同一host/job ID读取原终态，没有重提或取消。现已正式确认trnm-6e512-mldsa013-native01 / 1a260813a13-10ced-4865为exit2、输出完整耐久、0测试。该任务实际commit 5a05b18e1fc063647bbd870df86c311f35b30bd3，tree与Mac相同。

失败在trnm-protocol/src/content_commitment/tests.rs:204–206引用的tests/fixtures/cpq1-content-v1/vectors.json未物化，实际原blob b0efdbebad32de3b5081096a2b624a11605ff557。不是新ML-DSA签名语义失败，也不能列作PoN共识漏洞；Linux四消费者仍未通过。原终态/诊断位于rog-original-reconciliation。完整远端原档案/home/qian-qi/trnm-6e512-mldsa013-git-01/native-evidence01.tar.gz，430424字节，SHA256 500772b6b35166845e60e1bdadad6bb2581b4cb9f4ec9d4294b3183343bb9a53。

后续all-targets必须静态枚举include_str!/include_bytes!/跨目录模块，将实际已跟踪fixtures/scripts/formal输入按真实Git对象补齐，不改旧corpus、不从预期pin合成内容。该补齐已与DA新候选owner协调。

## 保留实际执行commit的最小交付

Mac原Git根：/Users/qianqi/trnm-6e512-mldsa013-mac-05/chain。

**Mac原pack绝对路径：/Users/qianqi/trnm-6e512-mldsa013-mac-05/source-export01/candidate-relative-948.pack。**

本地同字节文件：/workspace/scratch/6e512ffe68cd/mldsa_013_mac_execution/deliverable01/candidate-relative-948.pack。正常git pack-objects --stdout --revs --delta-base-offset --threads=2以b967 ^948生成，14真实objects、15941字节，SHA256 40e1921f5762d0facc09310bad055783bdf11ca3f0ff5e0f315a45bc6c5a7c2c；包含原commit、新trees和6变更blobs，未重写commit。导入方需具备真实948基线，正常index-pack/readback/merge保留原执行身份。source-export01.tar.gz保留原命令、parent、对象类型和changed-paths。

交付目录包含源pack、6文件补丁、官方ML-DSA归档、metadata gzip、prepare/native/format完整原始tar、原h启动/终态/输出收据、实际执行脚本、不可变分块下载收据和早期失败。所有原始日志可直接审阅，不需要重跑通过项。

## 仍须完成的对应与工程边界

新V3 source/provider gate要读取真实commit对象、完整manifest/lock集合、原metadata、官方provider代码并显式绑定平台。旧V1/V2冻结证据保留历史身份，不能直接授予新provider证明。新V3和DA修复是独立进行中的工作，不从这里推断已通过。

新CI还确认refresh_distributed_source_inventory.py --check拒绝旧embedded inventory，native未执行。post-DA候选冻结前须将实际Git tree的config+trillionnium/crates下全部.rs/.json/.der/Cargo.toml与物化路径做完整集合与字节对照，另加workspace Cargo.toml/lock与OUTPUT自身，再运行原generator并审阅真实小diff；禁止在sparse子集上刷新导致删路径。旧b967测试和旧CI失败保留。

本阶段不证明常数时间、完整密钥擦除、全平台兼容、全网络抗量子性、PoN正确性或Hepta默认演化闭环。所有qualification、production_activation、consensus_authority、final_use_authority仍为false。
