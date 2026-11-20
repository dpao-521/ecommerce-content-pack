# 电商商家全链路素材 Skill

给抖音、美团、小红书和淘宝商家准备一套可审阅的内容素材。提供商品、已确认卖点和交付范围，按平台生成标题、商品详情或团购文案、短视频脚本与分镜、海报提示词和评论回复。月包提供发布排期，每条排期都能跳到对应成稿。

- 在 Codex 对话中按 [SKILL.md](ecommerce-content-pack/SKILL.md) 执行，适合单次素材或月包。
- 用 Python 命令行批量生成和导出月包。Codex 负责调研与写作，程序负责校验和排版。

## 本地快速试用

需要 Python 3.10 或更新版本。在仓库根目录执行下列命令即可查看示例交付件。这一步只把现成草稿转成 Markdown。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python ecommerce-content-pack/scripts/pack.py render examples/coffee-pack.json --out deliverables/coffee-demo
```

Windows 可用 `.venv\Scripts\python.exe` 运行同样的命令。查看 `deliverables/coffee-demo/00-交付说明.md`，其中每条排期都链接到对应成稿。输出目录需尚未创建，每次可换新目录试用。

## 从商家简报生成

先安装并登录 Codex CLI。复制 [咖啡店简报示例](examples/coffee-brief.md)，换成商家的事实和交付数量，再运行：

```bash
.venv/bin/python ecommerce-content-pack/scripts/pack.py generate examples/coffee-brief.md --month 2027-01 --out deliverables/coffee-january
```

`generate` 会把简报交给已登录的 Codex，并默认启用公开网页搜索。页面访问或互动数据受限时，调研记录会注明覆盖缺口。加 `--no-search` 可只使用简报附带的资料，生成仍然需要 Codex 登录和网络。素材由商家审阅后再上线。

月包内的 `素材包.json` 可编辑，也可交给 Codex 补稿。改完用 `render` 导出到新目录。程序校验 JSON 结构、日期、平台、状态和编号，文案中的商品事实与平台规则仍需根据来源核对。 [月包数据格式](ecommerce-content-pack/references/pack.schema.json)

示例使用虚构商家。`deliverables/` 存放本地导出结果，已加入 Git 忽略规则。处理真实商家的简报和截图时，放在项目版本控制之外。

## 测试

```bash
.venv/bin/python -m unittest discover -s tests
```
