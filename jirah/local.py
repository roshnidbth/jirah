"""Run Patram 1.5 inside this process, so that a free 16 GB GPU is enough.

Two things make cross-examination affordable:
  - A page is read once. All questions about it then run as one batch that shares that single reading. This is exact, not an
    approximation: in Patram the picture comes before the question and never looks at it.
  - With int8=True the language model's weights are stored in 8 bits, with one scale per output, and turned back into half precision
    for each use. That leaves room for the page on a T4. With int8=False the released weights are used as they are.

Often the likely answer is known in advance: if Patram said "4842.00", the enlarged line should say the same. Such a guess is checked in
one step instead of being written out piece by piece (speculative decoding). Where Patram disagrees with the guess, it carries on in its
own words from there, so the reply is the same with or without a guess.
"""

import gc
import io
import json
import os
import pathlib
import time

os.environ.setdefault("PYTORCH_ALLOC_CONF", "expandable_segments:True")
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch import nn

from .patram import Reply


class Int8Linear(nn.Module):
    def __init__(self, w):
        super().__init__()
        s = w.float().abs().amax(1, keepdim=True).clamp(min=1e-8) / 127
        self.register_buffer("q", (w.float() / s).round().to(torch.int8))
        self.register_buffer("s", (s[:, 0] * 64).half())

    def forward(self, x):
        return F.linear(x / 64, self.q.to(x.dtype)) * self.s.to(
            x.dtype
        )  # the 64 keeps half precision far from overflowing


class Shelf:
    """Keys and values of one run: the page, shared by every question, and a short tail of its own for each question."""

    is_initialized = True

    def __init__(self, layers):
        self.page, self.tail, self.at, self.room, self.length = [None] * layers, [None] * layers, 0, 0, 0

    def get_seq_length(self, *_):
        return 0

    def clear_tails(self, room):
        self.tail, self.at, self.room = [None] * len(self.tail), 0, room

    def update(self, k, v, i, _=None):
        if not self.room:  # reading the page
            if self.page[i] is not None:
                k, v = torch.cat([self.page[i][0], k], 2), torch.cat([self.page[i][1], v], 2)
            self.page[i] = (k, v)
            return k, v
        if self.tail[i] is None:
            self.tail[i] = tuple(x.new_zeros(x.shape[0], x.shape[1], self.room, x.shape[3]) for x in (k, v))
        a, b = self.at, self.at + k.shape[2]
        K, V = self.tail[i]
        K[:, :, a:b], V[:, :, a:b] = k, v
        return K[:, :, :b], V[:, :, :b]


def attend(module, q, k, v, how, scaling=None, **_):
    """Attention over [shared page | own tail] without copying the page for every question."""
    page = how["shelf"].page[module.layer_idx] if how["tail"] else None
    if page is None:
        return F.scaled_dot_product_attention(q, k, v, attn_mask=how["mask"]).transpose(1, 2), None
    pk, pv = page[0][0], page[1][0]
    B, H, T, D = q.shape
    P, S = pk.shape[1], k.shape[2]
    q = q * scaling
    step = max(1, int(6e7 // (H * T * (P + S))))
    out = []
    for a in range(0, B, step):
        x, n = q[a : a + step], min(step, B - a)
        far = (x.transpose(0, 1).reshape(H, n * T, D) @ pk.transpose(1, 2)).view(H, n, T, P).transpose(0, 1)
        near = (x @ k[a : a + step].transpose(2, 3)).masked_fill(~how["mask"][a : a + step], float("-inf"))
        w = torch.cat([far, near], -1).softmax(-1, dtype=torch.float32).to(q.dtype)
        del far, near
        out.append(
            (w[..., :P].transpose(0, 1).reshape(H, n * T, P) @ pv).view(H, n, T, D).transpose(0, 1)
            + w[..., P:] @ v[a : a + step]
        )
    return torch.cat(out).transpose(1, 2), None


class LocalPatram:
    def __init__(self, path="bharatgenai/Patram1.5-7B", int8=False, dtype=None, device="cuda", revision=None):
        from huggingface_hub import snapshot_download
        from transformers import AutoConfig, AutoModelForImageTextToText, AutoProcessor
        from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS

        path = path if pathlib.Path(path).exists() else snapshot_download(path, revision=revision)
        self.device, self.calls, self.steps = device, 0, 0
        self.dtype = dtype or (
            torch.bfloat16
            if torch.cuda.is_available() and torch.cuda.get_device_capability()[0] >= 8
            else torch.float16
        )
        self.proc = AutoProcessor.from_pretrained(path, trust_remote_code=True)
        cfg = AutoConfig.from_pretrained(path, trust_remote_code=True)
        ALL_ATTENTION_FUNCTIONS.register("jirah", attend)
        with torch.device("meta"):
            net = AutoModelForImageTextToText.from_config(cfg, trust_remote_code=True, dtype=self.dtype)
        self._load(net, path, int8)
        self.net = net.eval()
        self.lm = net.model.language_model
        self.layers = len(self.lm.layers)
        self.tok = self.proc.tokenizer
        for layer in self.lm.layers:
            layer.self_attn.config._attn_implementation_internal = "jirah"
        self.bos = self.tok.bos_token_id or self.tok.eos_token_id
        self.stop = {100257, 100265}
        self._open = (None, None)
        self.spent = {}
        self._first = None

    def _load(self, net, path, int8):
        from safetensors import safe_open

        index = json.loads((pathlib.Path(path) / "model.safetensors.index.json").read_text())["weight_map"]
        for file in sorted(set(index.values())):
            with safe_open(str(pathlib.Path(path) / file), "pt", device=self.device) as f:
                for name in f.keys():
                    w = f.get_tensor(name)
                    owner, leaf = name.rsplit(".", 1)
                    mod = net.get_submodule(owner)
                    if int8 and ".language_model.layers." in name and isinstance(mod, nn.Linear):
                        parent, child = owner.rsplit(".", 1)
                        setattr(net.get_submodule(parent), child, Int8Linear(w))
                    else:
                        setattr(mod, leaf, nn.Parameter(w.to(self.dtype), requires_grad=False))
                    del w
            gc.collect()
            torch.cuda.empty_cache()
        rot = net.model.language_model.rotary_embs
        for name in list(rot):
            rot[name] = type(rot[name])(
                net.model.language_model.config, *(["default"] if name == "default" else []), device=self.device
            )
        left = [n for n, p in list(net.named_parameters()) + list(net.named_buffers()) if p.is_meta]
        assert not left, left[:5]

    def _room(self):
        """How many more tokens of keys and values fit on the GPU, leaving some memory to work in."""
        c = self.lm.config
        free = torch.cuda.mem_get_info()[0] + torch.cuda.memory_reserved() - torch.cuda.memory_allocated()
        return int(0.55 * (free - 1.3e9) / (4 * self.layers * c.num_key_value_heads * c.head_dim))

    def _clock(self, what, t):
        torch.cuda.synchronize()
        self.spent[what] = self.spent.get(what, 0) + time.time() - t
        return time.time()

    # ---- looking at pictures ----
    def _look(self, images):
        """Pictures as embedded tokens. Each row is [start, picture]."""
        pics = [
            (
                Image.open(io.BytesIO(i)).convert("RGB")
                if isinstance(i, bytes)
                else Image.fromarray(np.ascontiguousarray(i[:, :, ::-1]))
            )
            for i in images
        ]
        x = self.proc.image_processor(pics, return_tensors="pt")
        rows = [[self.bos] + self.tok.convert_tokens_to_ids(self.proc.get_image_tokens(g)) for g in x["image_grids"]]
        out = []
        view = tok = 0
        m = self.net.model
        for r, g, n in zip(rows, x["image_grids"].tolist(), x["image_num_crops"].tolist()):
            t = g[0] * g[1] + g[2] * g[3]
            ids = torch.tensor([r], device=self.device)
            out.append(
                m.build_inputs_embeds(
                    ids,
                    x["pixel_values"][None, view : view + n].to(self.device, self.dtype),
                    x["image_token_pooling"][None, tok : tok + t].to(self.device),
                )[0]
            )
            view += n
            tok += t
        return out

    def _run(self, emb, pos, shelf, mask, tail):
        return self.lm(
            inputs_embeds=emb,
            position_ids=pos,
            cache_position=pos[0],
            attention_mask=dict(shelf=shelf, mask=mask, tail=tail),
            past_key_values=shelf,
            use_cache=True,
        ).last_hidden_state

    def _read(self, image):
        """Read one page and keep it open, so that later questions about the same page are cheap."""
        if self._open[0] is image:
            return self._open[1]
        self._open = (None, None)
        t = time.time()
        emb = self._look([image])[0]
        t = self._clock("look", t)
        shelf = Shelf(self.layers)
        n = emb.shape[1]
        pos = torch.arange(n, device=self.device)[None]
        if self._first is None:
            self._run(emb[:, :1], pos[:, :1], shelf, None, False)
            self._first = list(shelf.page)  # the start token sees only itself: the same for every page
        shelf.page = list(self._first)
        self._run(emb[:, 1:], pos[:, 1:], shelf, None, False)
        shelf.length = n
        self._open = (image, shelf)
        self._clock("read", t)
        return shelf

    # ---- answering ----
    def _ids(self, prompt):
        return self.tok(f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n", add_special_tokens=False)[
            "input_ids"
        ]

    def _guess(self, q, text=""):
        """How the reply will probably go on, as pieces, with the end mark after it."""
        g = q.guess(text) if callable(q.guess) else ("" if text else q.guess)
        g = self.tok(g, add_special_tokens=False)["input_ids"][: q.limit] if g else []
        return g + ([100265] if g and not q.stop else [])

    def _top(self, hidden):
        p, t = self.net.lm_head(hidden).float().softmax(-1).topk(2, -1)
        return list(zip(t.tolist(), p.tolist()))

    def _write(self, h, lens, first, shelf, valid, qs, guesses):
        """Greedy decoding for a batch. h: the hidden states of prompt and guess, lens: where each prompt ends, first: the position after it."""
        B, S = valid.shape
        out, end, done, feed = [[] for _ in qs], [1.0] * B, [False] * B, [None] * B
        dev = self.device

        def follow(
            b, top, guess
        ):  # walk along the guess for as long as Patram agrees with it; returns how many pieces were right
            for j, (t, p) in enumerate(top):
                if t[0] in self.stop:
                    end[b], done[b] = p[0], True
                    return j
                if len(out[b]) >= qs[b].limit:
                    done[b] = True
                    return j
                out[b].append((t[0], p[0], t[1], p[1]))
                if qs[b].stop and qs[b].stop in self.tok.decode([x[0] for x in out[b][-12:]]):
                    done[b] = True
                    return j
                if j == len(guess) or t[0] != guess[j]:
                    feed[b] = t[0]
                    return j

        def split(top, sizes):
            i = 0
            return [top[(i := i + n) - n : i] for n in sizes]

        rows = [(b, lens[b] - 1 + j) for b in range(B) for j in range(len(guesses[b]) + 1)]
        top = split(self._top(h[[b for b, _ in rows], [j for _, j in rows]]), [len(g) + 1 for g in guesses])
        used = [follow(b, top[b], guesses[b]) for b in range(B)]
        valid = valid & (
            torch.arange(S, device=dev)[None] < torch.tensor([n + u for n, u in zip(lens, used)], device=dev)[:, None]
        )
        at = [f + u for f, u in zip(first, used)]
        while not all(done) and S < shelf.room:
            bits = [
                (
                    []
                    if done[b]
                    else (
                        [feed[b]]
                        + (self._guess(qs[b], self.tok.decode([x[0] for x in out[b]])) if callable(qs[b].guess) else [])
                    )[: shelf.room - S]
                )
                for b in range(B)
            ]
            k = max(map(len, bits))
            step = torch.arange(k, device=dev)
            own = step[None] < torch.tensor([len(x) for x in bits], device=dev)[:, None]
            mask = torch.cat(
                [
                    valid[:, None].expand(B, k, S),
                    ((step[None] <= step[:, None])[None] & own[:, None])
                    | torch.eye(k, dtype=torch.bool, device=dev)[None],
                ],
                -1,
            )[:, None]
            shelf.at = S
            h = self._run(
                self.lm.embed_tokens(torch.tensor([x + [self.bos] * (k - len(x)) for x in bits], device=dev)),
                torch.tensor(at, device=dev)[:, None] + step,
                shelf,
                mask,
                True,
            )
            top = split(self._top(h[own]), map(len, bits))
            used = [0 if done[b] else 1 + follow(b, top[b], bits[b][1:]) for b in range(B)]
            m = max(used)
            valid = torch.cat([valid, step[None, :m] < torch.tensor(used, device=dev)[:, None]], 1)
            S += m
            at = [a + u for a, u in zip(at, used)]
            self.steps += 1
        self.calls += B
        return [
            Reply(
                self.tok.decode([x[0] for x in r]).strip(),
                [[self.tok.decode([a]), b, self.tok.decode([c]), d] for a, b, c, d in r],
                e,
            )
            for r, e in zip(out, end)
        ]

    @staticmethod
    def _batches(order, cost, room):
        out = []
        for i in order:
            if out and (len(out[-1]) + 1) * max(cost(i), *map(cost, out[-1])) <= room:
                out[-1].append(i)
            else:
                out.append([i])
        return out

    @torch.inference_mode()
    def many(self, image, asks):
        """Many questions about one page."""
        shelf = self._read(image)
        shelf.clear_tails(1)
        res = [None] * len(asks)
        ids = [self._ids(q.prompt) for q in asks]
        gs = [self._guess(q) for q in asks]
        cost = lambda i: len(ids[i]) + len(gs[i]) + asks[i].limit
        for g in self._batches(sorted(range(len(asks)), key=cost), cost, max(400, self._room())):
            t = time.time()
            full = [ids[i] + gs[i] for i in g]
            T = max(map(len, full))
            at = torch.arange(T, device=self.device)
            n = torch.tensor([len(x) for x in full], device=self.device)
            lens = [len(ids[i]) for i in g]
            x = torch.tensor([r + [self.bos] * (T - len(r)) for r in full], device=self.device)
            valid = at[None] < n[:, None]
            shelf.clear_tails(T + max(asks[i].limit for i in g))
            h = self._run(
                self.lm.embed_tokens(x),
                (shelf.length + at)[None].expand(len(g), T),
                shelf,
                (at[None] <= at[:, None])[None, None] & valid[:, None, None]
                | torch.eye(T, dtype=torch.bool, device=self.device)[None, None],
                True,
            )
            t = self._clock("ask", t)
            for i, r in zip(
                g,
                self._write(
                    h, lens, [shelf.length + n for n in lens], shelf, valid, [asks[i] for i in g], [gs[i] for i in g]
                ),
            ):
                res[i] = r
            self._clock("write", t)
            shelf.clear_tails(1)
        return res

    @torch.inference_mode()
    def each(self, pairs):
        """One question each about many small pictures: [(image, Ask)]"""
        if not pairs:
            return []
        self._open = (None, None)
        t = time.time()
        emb = self._look([p[0] for p in pairs])
        self._clock("look small", t)
        qs = [q for _, q in pairs]
        res = [None] * len(qs)
        ids = [self._ids(q.prompt) for q in qs]
        gs = [self._guess(q) for q in qs]
        cost = lambda i: emb[i].shape[1] + len(ids[i]) + len(gs[i]) + qs[i].limit
        for g in self._batches(sorted(range(len(qs)), key=cost), cost, max(900, self._room())):
            t = time.time()
            rows = [
                torch.cat([emb[i][0], self.lm.embed_tokens(torch.tensor(ids[i] + gs[i], device=self.device))])
                for i in g
            ]
            lens = [emb[i].shape[1] + len(ids[i]) for i in g]
            n = torch.tensor([len(r) for r in rows], device=self.device)
            vis = torch.tensor([emb[i].shape[1] for i in g], device=self.device)
            T = int(n.max())
            at = torch.arange(T, device=self.device)
            valid = at[None] < n[:, None]
            pic = (at[None] >= 1) & (at[None] < vis[:, None])
            eye = torch.eye(T, dtype=torch.bool, device=self.device)[None]
            mask = (((at[None] <= at[:, None])[None] | (pic[:, :, None] & pic[:, None])) & valid[:, None] | eye)[
                :, None
            ]
            shelf = Shelf(self.layers)
            shelf.clear_tails(T + max(qs[i].limit for i in g))
            h = self._run(
                torch.stack([F.pad(r, (0, 0, 0, T - len(r))) for r in rows]),
                at[None].expand(len(g), T),
                shelf,
                mask,
                True,
            )
            t = self._clock("small", t)
            for i, r in zip(g, self._write(h, lens, lens, shelf, valid, [qs[i] for i in g], [gs[i] for i in g])):
                res[i] = r
            del shelf, h, rows
            self._clock("write small", t)
        return res
