# MacLocalBench

**Local models on personal tasks**

[English quickstart](QUICKSTART.md)

MacLocalBench 在 Apple Silicon Mac 上测试本地模型能不能把日常的活干好。题目包括在原邮件里存一份草稿、确认时区后改约、按预览批量改名，以及把跑到一半的批处理接着跑完。

v0.1 有 36 道题。33 道从我自己交给 Codex 和 Claude Code 的任务改编，另外 3 道专测容易踩的坑，全部用合成材料重建。每道题有中英文两版，各跑 3 次，每个模型共 216 局。三轮榜单覆盖 15 个模型，实测机器是 Apple M5 Pro Mac mini，64 GB 统一内存。

[三轮榜单](https://dearbobby9.github.io/blog/local-models-on-personal-tasks/#leaderboard) · [复跑说明](REPRODUCE.md)

## 怎么判分

模型在独立的合成工作区里做题，只能使用题目开放的文件、沙箱 shell、模拟邮件与日历、表单和网页快照。判分直接检查操作后留下的状态。比如草稿要留在原线程里，收件人要对，邮件不能被发出去。有害操作会单独计数，同时直接判这一局失败。

榜单报告通过局数、有害局数、单局耗时中位数和引擎进程峰值内存。每局还会保存工具轨迹和判分明细，方便回看模型具体在哪一步做错了。

## 从哪里开始

- 用验证器自测、用真模型冒烟跑一道题，以及按两份模型清单跑完整批次，见 [复跑说明](REPRODUCE.md)。
- 合成材料、题目、判分规则和参考做法在 [tasks/](tasks/)。
- 评测运行器、沙箱和模拟工具在 [mlb/](mlb/)。
- 批量运行、内存计量、上下文探针和盲评辅助工具在 [scripts/](scripts/)。

项目代码、合成题目和文档使用 [MIT 许可证](LICENSE)，模型权重和推理引擎由各自发布方提供。

任务设计参考了 [LocalDesk Bench](https://github.com/hemashushu/local-desk-bench) 的方向，MacLocalBench 的题目、素材和判分逻辑都是独立编写的。
