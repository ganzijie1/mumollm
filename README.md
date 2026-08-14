# mumollm

《维新之岚 幕末志士传》日中实时翻译与质量评测工具。

本仓库包含：

- SakuraLLM + llama.cpp + LunaTranslator 的配置和启动脚本；
- 68条幕末人物、藩名、官职、组织与历史事件术语；
- LunaTranslator 带时间戳历史记录的300句采集器；
- chrF++近似分数、COMET、术语准确率、漏译率和延迟分位数评测；
- 合成历史记录的回归测试。

## 不包含的内容

仓库不包含游戏本体、光盘镜像、存档、LunaTranslator、llama.cpp二进制或模型权重。请从各项目官方来源获取依赖。SakuraLLM模型受其自身许可证约束，不能因为本仓库使用MIT许可证而改变。

## 环境

- Windows 10/11
- PowerShell 5.1+
- Python 3.10+
- NVIDIA显卡建议至少8GB显存；本项目测试环境为RTX 3060 12GB
- [LunaTranslator](https://github.com/HIllya51/LunaTranslator)
- [llama.cpp](https://github.com/ggml-org/llama.cpp)
- [Sakura-7B-Qwen2.5-v1.0-GGUF](https://huggingface.co/SakuraLLM/Sakura-7B-Qwen2.5-v1.0-GGUF)

## 配置

1. 复制 `config.example.json` 为 `config.json`，填写三个本地路径。
2. 配置 LunaTranslator，并根据需要保留 Bing 对照组：

```powershell
.\scripts\configure_luna.ps1 `
  -LunaRoot C:\GameTranslationTools\LunaTranslator_x64 `
  -LlamaServer C:\GameTranslationTools\llama.cpp\llama-server.exe `
  -SakuraModel C:\GameTranslationTools\SakuraLLM\models\sakura-7b-qwen2.5-v1.0-iq4xs.gguf `
  -EnableBing
```

配置器会备份原始JSON，开启专有名词保护、双语历史自动保存、翻译器名和毫秒时间戳，并固定Sakura v1.0提示格式、温度0.1、单并行槽和4096上下文。

3. 启动服务和LunaTranslator：

```powershell
python .\scripts\start_translation.py
```

## 300句评测

初始化标注表：

```powershell
python .\evaluation\init_samples.py .\samples_300.csv
```

游玩后合并Luna历史：

```powershell
python .\evaluation\collect_history.py `
  --history-dir C:\GameTranslationTools\LunaTranslator_x64\cache\history `
  --samples .\samples_300.csv
```

在 `reference` 列填写独立人工校订译文。不要复制机器输出作为参考译文。

生成基础报告：

```powershell
python .\evaluation\evaluate.py `
  --samples .\samples_300.csv `
  --glossary .\data\bakumatsu_glossary.csv `
  --output .\report.json
```

安装 `requirements-comet.txt` 后可追加 `--with-comet`。COMET需要下载模型权重，且应在人工参考译文完成后运行。

## 指标说明

- `chrf_pp`：无外部依赖的字符1-6 gram和分段1-2 gram近似实现；不是sacreBLEU的逐字节复刻。
- `glossary.accuracy`：原文命中术语时，输出包含规定译名的比例。
- `omission_rate`：有原文但该引擎没有译文的比例。
- `latency_ms.p50/p95/p99`：原文进入历史到译文进入历史的时间差。
- `COMET`：基于原文、机器译文和人工参考译文的学习型指标。

PPL不作为主指标，因为中文困惑度只能衡量特定语言模型下的流畅性，不能确认译文是否忠实于日文原意。

## 测试

```powershell
python -m unittest discover -s tests -v
```
