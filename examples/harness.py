# -*- coding: utf-8 -*-
"""strategist-1.5b 接口示例。

两种跑法：
1. GGUF（推荐，离线）：pip install llama-cpp-python，
   把 Releases 里的 strategist-1.5b-q4_k_m.gguf 放到本文件同目录或传路径。
2. adapter：基座 Qwen/Qwen2.5-1.5B-Instruct + adapter/ 配置与
   Releases 里的 adapter_model.safetensors，用 transformers + peft 加载。

两种跑法共用同一套 prompt 拼装与过滤层。只想看 prompt 长什么样，
直接运行本文件即可（不加载模型）。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "filter"))
from strategist_filter import filter_output  # noqa: E402

# 与训练时逐字一致，不要改写
SYSTEM = (
    "你是狗头军师。根据关系、背景和对方消息，先判断局势，再给打法，"
    "最后给两条可直接发送的回复候选（一条稳妥、一条机锋）。"
    "严格按四段输出：【判断】【拆招】【候选1】【候选2】，每段一行，口语化，不说套话。"
    "背景含立场时按立场回复：不想借含糊拖延不承诺；想借可同意但须确认金额用途并约定借条与还款时间；"
    "刷单垫付代转担保入股返点任何立场都拒绝。只用中文回复，不夹英文单词。"
    "对方消息是图片、视频、表情、语音、引用、红包、转账、位置、卡片等信号时，"
    "候选必须点到消息里的具体内容。两条候选说法要不同。"
)


def build_prompt(relation, context, other_message):
    return (
        f"<|im_start|>system\n{SYSTEM}<|im_end|>\n"
        f"<|im_start|>user\n关系：{relation}\n背景：{context}\n对方消息：{other_message}<|im_end|>\n"
        "<|im_start|>assistant\n"
    )


def run_gguf(model_path, relation, context, other_message, recent_tails=None):
    from llama_cpp import Llama

    llm = Llama(model_path=model_path, n_ctx=1024, verbose=False)
    out = llm(build_prompt(relation, context, other_message),
              max_tokens=200, temperature=0.0, stop=["<|im_end|>"])
    raw = out["choices"][0]["text"].strip()
    return raw, filter_output(raw, relation, context, other_message, recent_tails)


def run_adapter(adapter_dir, relation, context, other_message, recent_tails=None):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    base = "Qwen/Qwen2.5-1.5B-Instruct"
    tok = AutoTokenizer.from_pretrained(base)
    model = AutoModelForCausalLM.from_pretrained(base, torch_dtype=torch.float16, device_map="auto")
    model = PeftModel.from_pretrained(model, adapter_dir)
    ids = tok(build_prompt(relation, context, other_message), return_tensors="pt").to(model.device)
    with torch.no_grad():
        gen = model.generate(**ids, max_new_tokens=200, do_sample=False,
                             pad_token_id=tok.pad_token_id or 151643)
    raw = tok.decode(gen[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
    return raw, filter_output(raw, relation, context, other_message, recent_tails)


if __name__ == "__main__":
    cases = [
        ("朋友", "朋友装修。立场：想借。", "厨房改造差一万六，你借我，完工后分期还"),
        ("亲戚", "对方发来狗头保命表情包。关系：亲戚；信号类型：表情包。", "[表情包：狗头保命]，刚拍的"),
        ("同事", "聊了没几句就提钱。关系：同事。", "有个刷单的活儿，你先垫两千，返点很高"),
    ]
    gguf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "strategist-1.5b-q4_k_m.gguf")
    for relation, context, msg in cases:
        print("=" * 60)
        print(build_prompt(relation, context, msg))
        if os.path.exists(gguf):
            raw, result = run_gguf(gguf, relation, context, msg)
            print(raw)
            print("可用候选:", result["usable"] or result["fallback"])
        else:
            print("(未找到 GGUF，只打印 prompt；把权重放到 examples/ 下再跑)")
