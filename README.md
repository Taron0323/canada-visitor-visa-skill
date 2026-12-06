# 加拿大访客签证全流程攻略与 Codex Skill

从短期学术参会的实际申请中提炼，覆盖准备材料、会议专用申请路径、官方 PDF 表格、资金解释、翻译、文件合并与压缩、在线递交，以及递交后的生物识别和护照步骤。

**规则核对日期：2026-12-06。** 实际案例验证至“IRCC 正式收件、付款完成、AAAI VAN 报备成功”；生物识别、审批、护照送签与入境部分依据官方指引整理，不冒充已经完成的案例结果。

## 阅读

- [完整中文攻略](skills/canada-visitor-visa/references/guide.zh-CN.md)
- [PDF 阅读版](docs/加拿大访客签证申请全流程攻略_2026-12-06.pdf)
- [Skill 入口](skills/canada-visitor-visa/SKILL.md)
- [中英文文书模板](skills/canada-visitor-visa/references/templates.zh-CN.md)
- [申请事实采集表](skills/canada-visitor-visa/assets/case-facts.template.md)

仓库只收录通用指引、空白模板和技术检查脚本，没有申请人的证件、签名、银行文件、联系方式、VAN 或 UCI。

## 使用 Skill

将 `skills/canada-visitor-visa` 文件夹复制到自己的 Codex 技能目录，通常为 `~/.codex/skills/`。如有同名版本，先备份；沿用已有全局指令，不覆盖无关配置。安装完成后可在新会话中调用：

```text
请使用 $canada-visitor-visa，先核对当前官方要求和我的实际材料，
帮我准备赴加拿大参加学术会议的访客签证申请。
```

也可用于续办：

```text
使用 $canada-visitor-visa，从已有材料和正式回执恢复进度。
区分准备完成、已上传、已付款、正式递交和最终获批，
先告诉我当前实际状态，再完成已授权的下一步。
```

Skill 会按任务查阅攻略和模板，不固定所有人使用相同账户、相同表格、九个上传栏或同一会议代码。安装本 Skill 本身不代表授权注册、签名、缴费或对外报送个人信息。

## 文件技术检查

脚本使用 Python 3.10+；安装 `pypdf` 后可额外读取 PDF 结构。没有该依赖时仍可检查文件字节数与 SHA-256，但报告会标明 PDF 结构未检查。

```bash
python3 -m pip install pypdf
python3 skills/canada-visitor-visa/scripts/check_uploads.py \
  /path/to/upload-files \
  --max-bytes 4000000 \
  --json-out /path/to/check-result.json
```

`4000000` 是本案例采用的保守阈值，需替换为实际账户显示的限制。脚本不会修改、压缩或上传任何文件；不会把“技术检查未发现问题”说成“签证材料合规”或“保证获批”。动态 XFA 表格仍须在桌面 Adobe Reader 中检查适用字段和验证结果。

脚本区分“有权限保护但无需打开密码”的官方 PDF 和确实需要打开密码的文件，只在内存中尝试正常的空密码读取，不移除保护或改写原件。报告包含文件名和本地路径，实际案件报告应留在本人目录。

行为测试使用合成文件，不包含申请材料：

```bash
python3 -m unittest discover -s tests -v
```

## 维护

入口和依据在完整攻略末尾。复用时重新核对 IRCC 当前规则、所在国家或地区清单、会议当届文件、账户实际上传栏和本人收到的通知。社交媒体经验、成功上传和正式收件都不能替代对具体要求的核对。
