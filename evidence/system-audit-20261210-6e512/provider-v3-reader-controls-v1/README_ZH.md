# V3 source/provider reader 的普通控制证据

两个新脚本按记录的 SHA-256 逐字节集成。CHECKPOINT 和原始 stdout/stderr 来自 Python 3.12.16 上的 13 项普通离线 metadata/Git 控制；未运行目标密码学程序。原执行的 da6053 工作树是草稿承载环境，不是 0.1.3 原生候选执行头。

完整 V3 gate 尚未执行，config 尚未创建，未接入工作流。它需要实际升级源码树、真实锁文件、真实 Cargo metadata 与原始执行字段对应；没有用预期值填补缺失材料。13项局部控制不关闭四消费者升级验证或全链 PQ 资格。历史 V1/V2 reader、输入和冻结证据保持原样。

新 reader 完整读取2676个既有声明路径，按128MiB批次读取实际Git对象并保留总量，检查完整工作区成员、真实解析图与zeroize接线、四直接消费者、上游归档和fallible API；原metadata argv/cwd/platform/target/commit/tree/lock保持实际身份。来源对应属于诊断证据，不构成独立远端执行证明或侧信道安全论证。
