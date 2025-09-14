import argparse, os, re, math
import pysrt
from transformers import MarianMTModel, MarianTokenizer
import torch

# ===== 可选术语表（翻译前后替换）=====
GLOSSARY_PRE = {
    # "TP53": "TP53",  # 识别后先统一格式
}
GLOSSARY_POST = {
    # "华生": "沃森",  # 译文修正示例
}
# ==================================

def sec_to_ts(t):
    ms = int(round((t - math.floor(t)) * 1000))
    s = int(t)
    hh = s // 3600
    mm = (s % 3600) // 60
    ss = s % 60
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

def wrap_lines(text, limit=42):
    # 把过长的字幕分成最多两行，尽量在标点或空格处断开
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    # 找一个合适的断点
    cut = max(text.rfind(" ", 0, limit), text.rfind("，", 0, limit), text.rfind("。", 0, limit))
    if cut < int(limit * 0.6):  # 找不到好断点就硬切
        cut = limit
    return text[:cut].strip() + "\n" + text[cut:].strip()

def load_mt():
    model_name = "Helsinki-NLP/opus-mt-en-zh"
    tok = MarianTokenizer.from_pretrained(model_name)
#    mt  = MarianMTModel.from_pretrained(model_name)
    mt  = MarianMTModel.from_pretrained(
        model_name,
        use_safetensors=True,         # 只加载 .safetensors
        low_cpu_mem_usage=True
    )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    mt.to(device)
    return tok, mt, device

def translate_batch(lines, tok, mt, device, max_chars=1500):
    out, batch = [], []
    acc = 0
    for line in lines:
        line = line.strip()
        # 术语表预处理
        for k, v in GLOSSARY_PRE.items():
            line = line.replace(k, v)
        batch.append(line)
        acc += len(line)
        if acc >= max_chars:
            out.extend(_run_batch(batch, tok, mt, device))
            batch, acc = [], 0
    if batch:
        out.extend(_run_batch(batch, tok, mt, device))
    # 术语表后处理
    post = []
    for z in out:
        for k, v in GLOSSARY_POST.items():
            z = z.replace(k, v)
        post.append(z.strip())
    return post

@torch.inference_mode()
def _run_batch(batch, tok, mt, device):
    inputs = tok(batch, return_tensors="pt", padding=True, truncation=True).to(device)
    gen = mt.generate(**inputs, max_new_tokens=256)
    return tok.batch_decode(gen, skip_special_tokens=True)

def process(en_srt, out_zh=None, out_bi=None, line_limit=42):
    if out_zh is None:
        out_zh = en_srt.replace(".en.srt", ".zh.srt")
    if out_bi is None:
        out_bi = en_srt.replace(".en.srt", ".bilingual.srt")

    subs_en = pysrt.open(en_srt, encoding="utf-8")
    lines_en = [s.text for s in subs_en]

    tok, mt, device = load_mt()
    print(f"[MT] device={device}  batch_size≈auto")
    lines_zh = translate_batch(lines_en, tok, mt, device)

    # 写中文 SRT
    with open(out_zh, "w", encoding="utf-8") as fz, open(out_bi, "w", encoding="utf-8") as fb:
        for s, zh in zip(subs_en, lines_zh):
            start = f"{s.start.hours:02d}:{s.start.minutes:02d}:{s.start.seconds:02d},{s.start.milliseconds:03d}"
            end   = f"{s.end.hours:02d}:{s.end.minutes:02d}:{s.end.seconds:02d},{s.end.milliseconds:03d}"
            en_txt = re.sub(r"\s+", " ", s.text).strip()
            zh_txt = zh.replace("（", "(").replace("）", ")").strip()
            zh_txt = wrap_lines(zh_txt, limit=line_limit)

            # 中文
            fz.write(f"{s.index}\n{start} --> {end}\n{zh_txt}\n\n")
            # 双语（上中文，下英文）
            bi_txt = f"{zh_txt}\n{wrap_lines(en_txt, limit=line_limit)}"
            fb.write(f"{s.index}\n{start} --> {end}\n{bi_txt}\n\n")

    print(f"✅ 中文字幕：{out_zh}")
    print(f"✅ 双语字幕：{out_bi}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("en_srt", help="英文 SRT 路径（例如 video.en.srt）")
    ap.add_argument("--zh", help="输出中文字幕路径（默认 *.zh.srt）")
    ap.add_argument("--bi", help="输出双语字幕路径（默认 *.bilingual.srt）")
    ap.add_argument("--limit", type=int, default=42, help="每行最大字符数（默认42）")
    args = ap.parse_args()
    process(args.en_srt, args.zh, args.bi, line_limit=args.limit)
