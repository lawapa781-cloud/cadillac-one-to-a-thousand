---
name: cadillac-one-to-a-thousand
description: 从一张照片拉远到整面照片墙，光线逐格点亮人物，最终合成发光标志。适合用自有照片制作品牌概念片、毕业纪念片、活动短片，或只生成分镜和 4×4 拼图提示词。
---

# 从一张照片到一千个瞬间

以本文件所在目录为起点。先读 [README.md](README.md) 和 [AGENTS.md](AGENTS.md)。

- 新创作第一轮只问主题，等真实回答。后续一轮只问一件事，跳过已知信息。继续旧项目、用户只要试跑样片时，直接执行相应步骤。
- 给出用量估算、工具分工和设备准备。先从收尾图形倒推近景和远景。只需提示词时，按 [创作模板](references/prompts.md) 交付独立可复制的中文提示词。
- 要视频时，读 [自检和导出](references/setup.md)。按设备选择 Python，先跑自检和预演，再运行 film.py。不要将演示缩略图当作用户的原片。
- 需要研究原片时按需查 [逐秒分镜](references/cadillac.md)、[九格动作词](references/motion-prompts.json) 和 [八帧对照](references/storyboard.jpg)。只读需要的拼图编号，避免默认加载全部 30 组长提示词。
- 在本地保留素材和工程，核实文件存在且可读再汇报。如缺生成或本地工具，明确交接到哪一步。
