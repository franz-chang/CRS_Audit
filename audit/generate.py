"""Optional offline generator replay. Pass a local Qwen3.5 checkpoint and extracted input file."""

import argparse, json, hashlib
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("inputs", type=Path)
p.add_argument("model", type=Path)
p.add_argument("output", type=Path)
p.add_argument("--size", choices=["4B", "9B"], required=True)
a = p.parse_args()
rows = [json.loads(l) for l in a.inputs.read_text().splitlines()]
assert len(rows) == len(set(x["id"] for x in rows)) == 200
tok = AutoTokenizer.from_pretrained(a.model, padding_side="left", local_files_only=True)
model = AutoModelForCausalLM.from_pretrained(
    a.model,
    local_files_only=True,
    dtype=torch.bfloat16,
    attn_implementation="sdpa",
    device_map={"": 0},
).eval()
bs = 8 if a.size == "4B" else 5
with a.output.open("x") as dest, torch.inference_mode():
    for start in [0, 100]:
        for i in range(start, start + 100, bs):
            chunk = rows[i : min(i + bs, start + 100)]
            prompts = [
                tok.apply_chat_template(
                    [
                        dict(role="system", content=x["system"]),
                        dict(role="user", content=x["user"]),
                    ],
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
                for x in chunk
            ]
            inp = tok(prompts, padding=True, return_tensors="pt").to("cuda:0")
            output = model.generate(
                **inp,
                do_sample=False,
                max_new_tokens=512,
                pad_token_id=tok.eos_token_id
            )
            for r, ids in zip(chunk, output[:, inp.input_ids.shape[1] :].tolist()):
                n = ids.index(tok.eos_token_id) if tok.eos_token_id in ids else len(ids)
                reply = tok.decode(ids[:n], skip_special_tokens=True).strip()
                print(
                    json.dumps(
                        dict(
                            id=r["id"],
                            model="Qwen3.5-" + a.size,
                            reply=reply,
                            n=n,
                            capped=n >= 512,
                            sha256=hashlib.sha256(reply.encode()).hexdigest(),
                        ),
                        ensure_ascii=False,
                    ),
                    file=dest,
                    flush=True,
                )
